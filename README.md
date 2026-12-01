# linux-pro68k

X68000 Compact XVI REDZONE 相当の **MC68000 / MMU なし / 12 MB** で、
Linux 7.3.4 と BusyBox を動かす実験的な移植。

XEiJ と実機の Compact XVI (24 MHz、本体 RAM 2 MB + 増設 RAM 10 MB、BlueSCSI v2) で、BusyBox のシェルまで起動する。

- 起動経路: FD 2 枚または SCSI ID 0 から Human68k と LOADLINU.X で起動する。Human68k を使わずに SCSI ID 0 のブートセクタから起動する経路もある ([独立IPL](docs/standalone-boot.md))。実機ではどちらの SCSI の経路も確認した。FD からの起動は XEiJ だけで確かめている。FD 版には ext2 と `/data` が入らない。
- SCSI: 内蔵の MB89352 を CPU の転送 (PIO) で使うドライバーがある。手順を SCSI ROM (XEiJ 同梱の `misc/scsi16.s`) に合わせ、実機 XVI でも読み書きできる。
- 保存: ラベル `pro68k-data` の ext2 のディスク (既定では SCSI ID 4) を `/data` に mount する ([データディスク](docs/data-disk.md))。実機 XVI で書いたファイルが、電源を入れ直した後も読めることを確かめた。
- 前面の電源スイッチを切ると、シャットダウンしてから電源が切れる。`reboot` は IPL ROM から起動し直す。

画面はテキスト VRAM の fbcon と標準キーボードを使う。
640×480を初期値とし、Opt.1＋テンキーの`+`／`-`で8×8・8×16・16×32の
フォントを切り替える。Opt.1＋F1〜F3でtty1〜tty3へ切り替え。
各VTとシリアルには独立したシェルを起動する。1024×848インターレースも選択可能。
操作・設定・検証範囲は [ローカルコンソール](docs/local-console.md) を参照。
シェルの `poweroff` は、電源スイッチが ON のままなら電源を切れないので、その旨を表示する (#86)。

## 構成

- Linux 7.3.4 に最小の X68000 BSP を追加。
- SCC-A: 78125 bps、8N1、フロー制御なし。コンソールは `ttyX0`。
- MFP タイマー C: 割り込みは 100 Hz。カーネルの HZ は 50 で、2 回に 1 回だけタイマー処理を行う ([理由](docs/timer-tick.md))。
- RAM: `0x000000–0xbfffff`、カーネルは `0x100000` に配置。
- BusyBox と uClibc-ng は 68000 / noMMU / bFLT 用にビルド。
- rootfs はカーネル内蔵 initramfs。永続的な保存は SCSI 上の ext2 (`/data`)。

## Debian Ports（段階検証中）

68060・MMUあり・140MiB構成で、[署名検証済みstage1 rootfs](docs/debian/README.md)の実行を確認した。
[Debian minbaseの認証済み構成とRAM試験](docs/debian/minbase.md)を記録。RAMだけの標準second stageはPerl再展開時のOOMで未完。別のSCSI/ext2上では正規second stage後、全80件の設定済み状態・audit・Perlなどを独立再起動で確認した。[初回終了値未観測・停止後修復と検証記録](docs/debian/disk/README.md)を参照。
既存のMC68000 noMMU構成とは別の実験。

## ビルド

macOS から Docker の Linux 環境を使用する。Linux ソースは大文字小文字を
区別する専用ボリュームに展開する。準備中の手順は `scripts/` を参照。

```sh
./scripts/setup-build.sh
# 初回のユーザーランドはツールチェーンからビルドするため時間がかかる
./scripts/docker-exec.sh /project/scripts/build-userland.sh
./scripts/docker-exec.sh /project/scripts/build-kernel.sh
# Human68k 用 elf2x68k ツールチェーンが必要
make -C bootloader
```

生成物は `artifacts/`。コンテナとボリューム名は worktree のパスから分離して生成する。
ローカル設定は `build/env.sh` に保存する。

## 複数エージェントでの開発

ルートの checkout は main に保ち、各エージェントはプロジェクト内の
`.codex/worktrees/<task-name>/` に別 worktree と Issue ブランチを作る。
成果物は PR で統合し、main へ直接 push しない。詳細は [AGENTS.md](AGENTS.md)。
ビルドボリューム、エミュレータ設定、ディスクコピー、シリアルポートも分離する。

## エミュレータ

XEiJ 0.26.10.08 を使用。既存の XEiJ ディレクトリを指定する。
独自の設定・フロッピーコピーを `build/` に置き、利用者の設定を保存しない。

```sh
XEIJ_HOME=/path/to/xeij ./scripts/run-xeij.sh
# 別のターミナルから、デバッガーによる最初のカーネル起動試験
python3 tests/xeij/keyboard-test.py
```

この試験は生カーネルのメモリロードを使う。LOADLIN.X と媒体の検証とは別。
`tests/xeij/SerialConsole.java` は TCP の実データを表示・記録する端末。
XEiJ の受信 FIFO の制約を避ける試験では、150 ms の文字間隔で入力し、
次のプロンプトを待つ。これは回線の速度上限ではない。

SCC は 5 MHz / (32 × (時定数 + 2))。時定数 0 で 78125 bps となる。
作者の別の (非公開の) X68000 用リポジトリにある、実機 XVI のシリアル設定を参照した。
`CONFIG_X68000_BAUD` でブート時の速度を選ぶ。`stty` による速度変更は未実装。
起動失敗時の `!` は独自の致命例外マーカーで、成功を表すものではない。

## 想定する起動媒体

Human68k の `LOADLINU.X` がファイルを RAM にロードしてから Linux に移る (Human68k を使わない経路は [独立IPL](docs/standalone-boot.md))。#84 より前の名前は `LOADLIN.X` で、それ以前の検証記録やログにはこの名前が出てくる。
Linux 移行後に Human68k へ戻る機能はない。`reboot` は IPL ROM から起動し直す。

- FD: 1.2 MB × 2 枚に分割した Linux イメージを読み込む。
- SCSI: ID 0 を小さな Human68k 起動用 HDD にし、ローダーとイメージを置く。
- ID 1 以降: Linux 用の独立したディスク。68000 版は、ラベル `pro68k-data` の ext2 (ディスク全体) を `/data` に mount する。書き込めるのはカーネルで指定した一つの ID (既定は ID 4) だけで、ID 0 には書かない。既存 HDD のパーティションは変更しない。
- ext4 は評価していない。

## 記録

- [全体 Issue とマイルストーン](https://github.com/j3tm0t0/linux-pro68k-private/issues/1)
- [ミッションログ形式の記事下書き](https://github.com/j3tm0t0/linux-pro68k-private/wiki/Mission-Log)
- [起動シリアルログ](logs/README.md)
- `docs/issue-plan.json`: 各段階の作業と完了条件。

以下の起動時間はPR #30のシリアル専用構成の過去の計測。画面対応版の起動時間とは別。

24 MHz の初回計測は、RAM に直接置いたカーネルからプロンプトまで約 25.3 秒。
単一試行、時刻サンプリングは約 100 ms。媒体読み込みは含まない。
[測定値](docs/debugger-boot-time.json) と [端末画面](docs/images/serial-shell.png) を参照。
`/proc/cpuinfo` の Clocking は遅延ループ由来の推定値で、XEiJ の設定は 24.0 MHz。

## ソース版とライセンス

[採用ソース・取得先・ライセンス・更新方針](docs/sources.md)と
[固定版／チェックサム台帳](docs/sources.lock.json)を参照。Buildrootは固定コミットの
開発スナップショットで、カーネル用・ユーザーランド用・Human68k用のコンパイラを区別する。

## 一次資料

- [Linux m68k](https://github.com/torvalds/linux/tree/master/arch/m68k)
- [NetBSD/x68k SCC](https://github.com/NetBSD/src/blob/trunk/sys/arch/x68k/dev/zs.c)
- [NetBSD/x68k MFP](https://github.com/NetBSD/src/blob/trunk/sys/arch/x68k/dev/mfp.c)
- [XEiJ](https://stdkmd.net/xeij/)
- [Palm の 68000 noMMU 移植事例](https://github.com/jsmemfault/uclinux)

カーネル改変・ローダー・検証ツールのライセンスは GPL-2.0。
Human68k、ROM、XEiJ 本体は同梱しない。Linux、BusyBox、libc などの
第三者ソフトウェアは各プロジェクトのライセンスに従う。

## 初回の媒体起動計測

XEiJ 0.26.10.08、MC68000、12 MiB、24.0 MHz、78125 bps。各 1 試行、時刻の取得は約 100 ms 間隔。実機での起動時間ではない。

| 経路 | 電源投入からプロンプトまでの実時間 | エミュレータ内時間 | 記録 |
| --- | ---: | ---: | --- |
| FD 1.2 MB × 2 枚 → Human68k → LOADLIN.X | 39.89 秒 | 39.93 秒 | [JSON](docs/fd2-boot-time.json) |
| SCSI ID 0 → Human68k → LOADLIN.X | 35.06 秒 | 35.01 秒 | [JSON](docs/scsi0-boot-time.json) |

SCSI 試験では FD と HFS を外し、フォールバックしないことを確認した。
SCC 初期化時に XEiJ の送信キューが切り替わるため、保存ログは最初の
ローダー文字列とカーネルバナーの先頭が一部欠けている。観測した生ログは補完していない。

## 媒体イメージの生成

`make-media.py` は利用者の Human68k システム FD と rb-cli を使い、
FD 2 枚と小さな SCSI HDD を `artifacts/` に生成する。
SCSI は XEiJ のフォーマッターで作った **512 バイトセクター**の
起動テンプレートを `--hdd-template` に渡す。1024 バイトセクターの
イメージは今回の XEiJ では受け付けられない。

```sh
# 既定のビルド (ext2 と /data を含む) は FD 2 枚に入らないので、SCSI だけを作る
python3 scripts/make-media.py --human /path/to/HUMAN302.XDF \
  --rb-cli /path/to/rb-cli --hdd-template /path/to/scsi-template.hds --hdd-only
```

FD 版は、`build-userland.sh` と `build-kernel.sh` の両方を `env PRO68K_STORAGE_PROFILE=baseline` で実行してから、`--hdd-only` を付けずに `make-media.py` を実行する。FD 版には ext2 が入らず、`/data` は使えない ([データディスク](docs/data-disk.md) の「ビルドの種類」)。

XEiJ 用 BootAgent の `format /absolute/path/scsi-template.hds 8` コマンドで、
内蔵フォーマッターから 8 MiB のテンプレートを作成できる。
ログとハッシュは残すが、Human68k を含むディスクイメージは Git に同梱しない。


## MMUありの通常Linux（68060）

既存の68000/noMMU版と別に、XEiJ 060turbo・MC68060 75MHz・本体12MiB＋local128MiBで、通常の`CONFIG_MMU=y`カーネルを実行した。通常ELFのPID1、fork、子のSIGSEGV隔離まで検証済み。このELF隔離試験はデバッガーRAMロードの試験であり、MMU版のHuman68k媒体起動や後続のDebian rootfs実行試験とは別に記録している。[実装・検証・再現手順](docs/mmu-bringup.md)を参照。


## Debian Ports m68k stage1

MMU版の68060/75MHz・140MiB構成で、Debian Portsのglibc 2.43-7、dash、mawkが実行できた。動的ローダー、子プロセスとwait、実シリアル入力、RAM上のファイル読み書きを確認。[実行記録](docs/debian/stage1-runtime.md)を参照。署名確認したパッケージpayloadの段階で、maintainer scriptsを実行したminbaseインストールや永続ディスクrootfsの成功とは区別する。

## MMU版のswapファイル

ext2 のルート上の 64 MiB の swap ファイルを使う、選んで使う設定 (`CONFIG_SWAP=y`) がある。XEiJ の 060 (75 MHz、140 MiB) で、ページが swap に追い出されて読み戻されることを確かめた。[記録](docs/swapfile/README.md)を参照。

## MMU版のSCSI disk-root起動

68060/75MHz・140MiBで、ROM→独立IPL0→initrdなしの通常MMU Linux→ID1 ext2を実root→Debian GNU dashまで起動した。独立再起動のroot上ファイルhash一致、rootのread-only再mountと終了後fsckも確認。[配置・実ログ・実画面](docs/disk-root/README.md)を参照。これは認証済み未configured GNUtools seedで、構成済みminbaseとは区別する。

## MMU版のDebianとSCSI ext2

68060/75MHz・140MiBの通常MMU Linuxから、Debian GNUツールで新規SCSI ID1全体のext2をmount/read/write/sync/umountし、独立したXEiJプロセスで再起動後もファイルのSHA256一致を確認した。ID0常時保護とSG_IOエラー後の正常読み出しも検証。[構成・再現手順・生ログ](docs/mmu-storage/README.md)を参照。この試験はRAMロードで、設定済みminbaseやディスクroot起動とは分けている。

## MMU版の X Window System

68060/75MHz・本体12MiB＋local128MiBの pix68k で、Xvfb、本体のグラフィック VRAM に描く Xorg、TS-6BGA に描く Xorg の 3 通りで X を動かし、twm と xterm などの窓が出るところまで確かめた。実機では試していない。[手順と結果](docs/x11.md)を参照。

## MMU版のSCSI直接起動

68060/75MHz・本体12MiB＋local128MiBでは、ROMから独立IPLと060用stage2を経て、通常のMMU LinuxとDebian stage1 dashをSCSI0だけで起動できる。FD/HFS/Human68kやデバッガーRAM注入を使わず、MMU有効状態と対話コマンドまで確認。[配置・再現手順と実測ログ](docs/mmu-media/README.md)を参照。MMU版のコンソールはシリアルだけで、テキスト画面とキーボードには対応していない (X の画面は「MMU版の X Window System」の節)。

## Human68kを使わない直接起動

新しい専用SCSI媒体へ自作IPLと生カーネルを配置し、ROM IPLからLinux/noMMUと
BusyBoxへ直接入る経路も用意している。Human68kやFATは使用せず、ROM IOCSで読み出す。
XEiJのMC68000・24MHz・12MiBでSCSI単独起動と画面・キー・3VTを確認。
形式・制限・生成手順は [独立IPL](docs/standalone-boot.md) を参照。

## このリポジトリについて

開発中の作業リポジトリから、ソース、スクリプト、文書を節目ごとにまとめて公開している。
シリアルの生ログ (`logs/`) は含めていない。文書の中の `logs/` への参照は、この公開版では読めない。
検証記録の JSON などにあった作業環境の絶対パスは、`<project-root>` と `~` に置き換えた。
Issue、PR、Wiki へのリンクは非公開の作業リポジトリ (`linux-pro68k-private`) を指す。

SCSI ドライバー (`kernel/x68k-scsi.c`) の SPC の手順は、XEiJ (Makoto Kamada 氏、https://stdkmd.net/xeij/) の `misc/scsi16.s` を参考に書いた。
