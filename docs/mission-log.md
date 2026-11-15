# X68000 REDZONE Linux 起動ミッションログ 下書き

ミッション開始。搭載 CPU は MC68000、動作周波数は 24 MHz を想定。メモリは 12 MB。目標は、この X68000 Compact XVI REDZONE で Linux 7.3.4 を起動し、シリアルから BusyBox のシェルを使うこと。現時点でカーネルの RAM 認識、タイマー、シリアル TTY 初期化までは確認できた。シェルはまだだ。プロンプトが出るまで、勝利宣言は保留する。

# ミッションログ 01 MMU は積んでいない

最初の仮説は「Linux なら 68030 と MMU が要る」だった。調べると、現行カーネルには MMU を使わない 68000 向けの構成も残っていた。通常の MMU あり構成なら 68020 と 68851、または MMU 搭載の 68030 以降が対象になる。今回は `CONFIG_MMU=n` で行く。足りない部品が必須ではないと分かった。これは幸先がいい。ただし X68000 の機種対応は別途書く必要がある。無料で解決した問題の隣には、たいてい実装待ちの問題が座っている。[Linux の CPU 設定](https://raw.githubusercontent.com/torvalds/linux/master/arch/m68k/Kconfig.cpu)

# ミッションログ 02 装備を確認する

| 項目 | 構成 |
| --- | --- |
| 対象機 | X68000 Compact XVI REDZONE |
| CPU | MC68000 24 MHz を想定 |
| メモリ | 12 MB |
| カーネル | Linux 7.3.4 とローカルの X68000 BSP |
| コンソール | SCC チャネル A、9600 bps、8N1、フロー制御なし |
| ユーザーランド | 68000 用にビルドした BusyBox 1.38.0 と uClibc 系 libc |
| 動作確認 | XEiJ 0.26.10.08、MC68000、12 MB |
| 最初の目標 | シリアルから BusyBox のシェルを操作する |

# ミッションログ 03 LOADLIN.X を作る

Human68k は、すでに FD と SCSI のファイルを読める。ならば働いてもらおう。DOS の loadlin.exe と同じ発想で、Human68k 上の `LOADLIN.X` がカーネルと内蔵ルートファイルシステムを RAM に読み込む。その後、割り込みを止め、小さな引き継ぎコードで配置を整えて Linux にジャンプする。ここから先、Human68k の仕事は終わりだ。戻るときはリセットを押す。ローダーはコンパイル済みで、この経路からの起動確認はこれから行う。

```text
Human68k
  → LOADLIN.X
  → RAM にカーネルと initramfs を読み込む
  → Linux の機種初期化
  → SCC シリアルコンソール
  → BusyBox /bin/sh を目指す
```

# ミッションログ 04 起動媒体を確保する

補給案は二つある。FD なら 1.2 MB を 2 枚。片方に最小 Human68k と `LOADLIN.X`、Linux イメージの前半を置き、もう片方に後半を置く。SCSI なら ID 0 に小さな Human68k 起動ディスクを用意して、ローダーと Linux イメージをまとめて置く。既存 HDD のパーティションを切り直す計画はない。起動を試すために、元の作業環境まで遭難させる必要はない。

ID 1 以降の SCSI ディスクは、後で Linux 用ストレージにする。ext4 は候補だが、先に Linux 側の SCSI ドライバーが必要になる。最初のルートファイルシステムは RAM 内の initramfs に置く。まずシェルを確保する。永続ストレージの話は、それからだ。

# ミッションログ 05 時計と通信機を動かす

最小の機種対応を書いた。SCC のチャネル A で文字を送受信し、MFP タイマー C から 100 Hz の周期割り込みを入れる。RAM 配置と例外ベクターも設定する。さらに、68000 の通常例外フレームは 6 バイトなので、Linux 内部で扱う形との変換を追加した。2 バイトの差。サイズだけ見れば小さい。復帰先の PC を壊すには十分だ。異常時にはスタックとレジスターを RAM に残して、エミュレータから回収する。

# ミッションログ 06 奇数番地で停止する

最初の停止原因は、per-CPU 初期化のスタック配列だった。逆アセンブルすると、GCC が奇数アドレスへの `move.l` を生成していた。68000 はこれを許さない。配列に 2 バイト整列を指定して先へ進めた。次はデバイス初期化で、隣接した bool の初期化が奇数アドレスへの `clr.w` になっていた。こちらはローカルの構造体配置を調整した。CPU は仕様どおりに仕事をしている。こちらが「たぶん大丈夫」と思っていた部分を、一つずつ正確に止めてくれる。今回の回避策を記録し、残りの実行経路も調べる。

# ミッションログ 07 Linux から通信が来た

```text
X68000: MC68000, no MMU, 12 MiB RAM, SCC-A 9600 8N1
uClinux with CPU MC68000
NR_IRQS: 32
clocksource: mfp-c: mask: 0xffffffff ...
Calibrating delay loop... 2.20 BogoMIPS (lpj=11008)
Memory: 8448K/12288K available ...
devtmpfs: initialized
clocksource: Switched to clocksource mfp-c
X68000 SCC-A ttyX0 ready (polled RX)
```

XEiJ の RS-232C を TCP 経由でつなぐと、上のログが届いた。RAM は 12288 KB、MFP のクロックソースとシリアル TTY も初期化できている。その後は `/bin/sh` の起動を試みるところまで進んだが、例外で停止している。カーネルが話し始めたのは前進だ。まだこちらの命令は聞いてくれない。次はユーザーランドへの引き継ぎを調べる。

# ミッションログ 08 24 MHz の所要時間を測る

起動時間の測定は、シェルが操作可能になってから行う。Human68k のローダー開始からの時間と、Linux に制御を渡してからの時間を分ける。FD と HDD の読み込み時間も混ぜない。さらに、エミュレータ内の経過時間とホスト側の実時間を併記する。数字が出たら嬉しいが、別のものを測った数字では困る。成功した起動の全シリアルログと、XEiJ・シリアル端末のスクリーンショットもここへ追加する。

# 次のミッション

- initramfs 展開と BusyBox の起動

- シリアル入力からコマンドが実行できること

- `uname`、`/proc/cpuinfo`、メモリ使用量の確認

- Human68k の `LOADLIN.X` 経由での再現

- FD 2 枚と SCSI ID 0 の起動テスト

- 24 MHz での時間計測とスクリーンショット保存

# 参照

- [Linux Kernel Archives](https://www.kernel.org/)

- [Linux m68k の CPU 設定](https://raw.githubusercontent.com/torvalds/linux/master/arch/m68k/Kconfig.cpu)

- [Linux m68k の機種設定](https://raw.githubusercontent.com/torvalds/linux/master/arch/m68k/Kconfig.machine)

- [NetBSD x68k の SCC 実装](https://github.com/NetBSD/src/blob/trunk/sys/arch/x68k/dev/zs.c)

- [NetBSD x68k の MFP 実装](https://github.com/NetBSD/src/blob/trunk/sys/arch/x68k/dev/mfp.c)

- [XEiJ](https://stdkmd.net/xeij/)
