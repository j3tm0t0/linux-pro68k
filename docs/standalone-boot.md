# Human68kなしのSCSI起動 (#40)

ROM IPL → 自作IPL → Linux/noMMU → initramfs → BusyBoxを目指す経路。
Human68k、DOS、FAT、パーティションテーブルを必要としない。
ファームウェアのROM IOCS（TRAP #15のSCSIサービス）は使用する。
既存のLOADLIN.X方式は変更しない。

## 媒体とメモリ

新しい512-byte-sectorのSCSIイメージだけを作成する。既存媒体へのインストールは
実装していない。builderは出力イメージとmanifestが存在すると停止する。
ユーザーのHDDや既存パーティションを変更しない。

| ディスク位置 | 内容 |
|---|---|
| 0 | `X68SCSI1`、512-byte-sectorとディスクのrecord数 |
| 1024 (LBA 2) | 自作IPL（最大1024 bytes）、ROMが0x2000へロード |
| LBA 64 (32 KiB) | 0x100000へロードする生カーネル＋内蔵initramfs |

IPLには、カーネルのLBA、byte長、sector数、パディング込みbig-endian longwordの
加算チェックサムを保存する。実行時にREAD CAPACITYで512-byte-sectorを確認し、
長さ・RAM範囲・媒体範囲・sector数の整合を検査する。
S_READで最大64 sectorsずつ読み、チェックサムと先頭命令を検査してジャンプする。
チェックサムは転送エラー検出用で、暗号学的な真正性検証ではない。

IPLは0x2000、スタックは0xf0000、カーネルは0x100000。
今回の形式はMC68000/noMMU専用で、先頭が`move.w #imm,sr`の既存raw kernelを対象にする。
68060/MMUありELFの起動情報やページテーブルは、別の起動形式として対応が必要。
最大12MiBのRAM境界を越えないことも検査する。

## ビルドと生成

専用worktreeで実行する。ホストにelf2x68kのbinutilsが必要。
`artifacts/linux.bin`には、対応する生成済みの68000カーネルを用意する。

```sh
make -C bootloader/standalone
python3 scripts/make-standalone-media.py \
  --ipl artifacts/pro68k-ipl.bin --kernel artifacts/linux.bin \
  --output artifacts/pro68k-standalone-scsi.hds
```

ROMのSCSI起動IDにこの専用ディスクを設定し、FDとHFSを切り離して起動する。
失敗時はシリアルへ理由を出し停止する。再試行はリセットから行う。
画面を初期化するのはLinuxのfbconで、IPL自体の診断はSCC-A 78125bps。

## 一次実装

ディスクヘッダーとROM入口の仕様、IOCS呼出規約を以下と照合した。
コードをコピーせず、このローダーのために小さく実装している。

- [NetBSD mboot入口](https://github.com/NetBSD/src/blob/trunk/sys/arch/x68k/stand/mboot/srt0.S)
- [NetBSD mboot](https://github.com/NetBSD/src/blob/trunk/sys/arch/x68k/stand/mboot/mboot.c)
- [NetBSD xxbootのSCSI読み出し](https://github.com/NetBSD/src/blob/trunk/sys/arch/x68k/stand/xxboot/boot.S)
- [NetBSD IOCS API](https://github.com/NetBSD/src/blob/trunk/sys/arch/x68k/stand/libiocs/iocs.h)
- XEiJ `xeij/SPC.java` の `spcIsHds`：ヘッダーのsector長とrecord数。

検証経路と生ログ・実画面は、起動試験の結果とともに追記する。

## 検証済みの範囲

2026-11-16、XEiJ 0.26.10.08、MC68000・24MHz・12MiB・640×480、SCC-A 78125bps、
専用TCP54375。Human68k/FDD/HFSを接続せず、この新規ディスクからROMを実行して起動した。
RAM注入は使わない。カーネルは#4の空volumeから生成したものを使用。

標準キーボードからのuname、全3フォントの端末寸法、ショートカット消費、独立した3VT、
フォント保持を確認した。試験後に自分のXEiJとシリアルGUIを終了した。

- [生ログ](../logs/2026-11-16-standalone-scsi.log)
- [統合試験結果](standalone-boot-test.txt)
- [実画面](images/standalone-scsi.png)
- [媒体配置とハッシュ](standalone-media-manifest.json)
- [builderの入力・既存ファイル保護試験](standalone-builder-validation.json)

シリアル先頭のIPLメッセージはSCC初期化の影響で一部欠けている。保存したログを補完していない。
チェックサムOKのメッセージと、その後のLinux起動・コマンドの出力は保存されている。
カーネルpayloadの1 byteを破損させ、ROM実行でチェックサム不一致を検出して停止する
異常系も確認した。Linuxのバナーは出ず、停止時のPCは0x2170、SRは0x2700。
[異常系の記録](standalone-runtime-negative.json)と
[生ログ](../logs/2026-11-16-standalone-bad-checksum.log)を参照。
SCSIハードウェア障害や他の異常系は未検証。
FD と MMUあり版は未検証。実機の Compact XVI (24 MHz、BlueSCSI) では、#93 の検証時の main (7eea176) のカーネルで作り直した媒体で起動を確かめた (#93。記録は `logs/2026-11-standalone-realhw/`)。


## XEiJの正常終了

検証終了時はアプリ内の終了処理 `xeij.XEiJ.prgTini()` を使う。
このルーチンはCPUを停止し、FD/SASI/SCSI/HFS/SCC等を終了してからexit 0する。
killall、名前一致pkill、一括シグナル送信は使わない。

終了コマンドを持たない既存の自分のJVM用に、`tests/xeij/XEiJQuitAgent.java`を用意した。
JDK Attachで指定したPIDの`java.io.tmpdir`が自分のrun directoryと実pathで一致し、
`sun.java.command`がXEiJであることを、呼出側とagent側の両方で確認する。
その後EDTから公式終了ルーチンを呼び、15秒以内の終了を待つ。
不一致やタイムアウトでもkillへフォールバックしない。PIDは起動記録と実引数で
所有を確認した個体に限る。名前だけで任意のJavaプロセスを選ばない。

今回の破損媒体試験で、媒体終了処理・ソケットcloseとプロセスのexit 0を確認した。
[終了処理の抜粋ログ](../logs/2026-11-16-xeij-graceful-shutdown.log)は、
エミュレータログからの抜粋であり、全起動ログではない。


## レビュー後の最終確認

IOCSはD0=0のみ成功で、負のエラーだけでなく正のSCSIステータスも返す。
Astraレビューの指摘により、S_READCAPとS_READの両方を非ゼロなら停止する判定へ修正した。
最初の媒体から変更したbyteは、この二つの分岐命令の条件だけ。
最終媒体を改めてROMから起動し、unameとシリアルシェルのマーカーを確認した。
さらにpayloadを1 byte壊した媒体でチェックサム拒否を再確認した。

- [最終起動結果](standalone-final-boot.json) / [生ログ](../logs/2026-11-16-standalone-final-boot.log)
- [最終破損拒否](standalone-final-negative.json) / [生ログ](../logs/2026-11-16-standalone-final-bad-checksum.log)

電源投入からシリアルプロンプトまで約32.76秒（24MHz、各1試行、ホスト実時間）。
旧シリアル専用版のHuman68k起動とはカーネル・ユーザーランド・画面条件が違うため、
単純な速度向上の比較には使わない。どちらの最終試験も公式終了処理からexit 0を確認した。

終了helperには`--request-only`もある。Python Popen等でJVMを子として起動した場合は、
このモードで正常終了を要求した後、親自身が`wait()`してexit codeを確認する。
外側のJavaが先に終了待ちすると、親が子のゾンビを回収できず相互待ちになる場合がある。
この待機タイムアウトを一度観測し、上記の親による回収方式でexit 0を再確認した。
request-only自体は終了完了を主張せず、タイムアウト時もkillは行わない。
