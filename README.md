# linux-pro68k

X68000 Compact XVI REDZONE 相当の **MC68000 / MMU なし / 12 MB** で、
Linux 7.3.4 と BusyBox のシリアル起動を目指す実験的な移植。

現在は **XEiJ でカーネル初期化と `/bin/sh` 起動の試行まで到達**。
BusyBox のプロンプト、LOADLIN.X 経由の起動、FD / HDD 起動は検証中。
実機動作は未確認。

## 構成

- Linux 7.3.4 に最小の X68000 BSP を追加。
- SCC-A: 9600 bps、8N1、フロー制御なし。コンソールは `ttyX0`。
- MFP タイマー C: 100 Hz。
- RAM: `0x000000–0xbfffff`、カーネルは `0x100000` に配置。
- BusyBox と uClibc-ng は 68000 / noMMU / bFLT 用にビルド。
- 最初の rootfs はカーネル内蔵 initramfs。Linux の SCSI / FS は後続段階。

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

生成物は `artifacts/`。ビルド用コンテナは `pro68k-build`、ボリュームは
`pro68k-build`。既存の同名環境を再利用するので、他の用途には使わないこと。

## エミュレータ

XEiJ 0.26.10.08 を使用。既存の XEiJ ディレクトリを指定する。
独自の設定・フロッピーコピーを `build/` に置き、利用者の設定を保存しない。

```sh
XEIJ_HOME=/path/to/xeij ./scripts/run-xeij.sh
# 別のターミナルから、デバッガーによる最初のカーネル起動試験
python3 tests/xeij/serial-test.py 45
```

この試験は生カーネルのメモリロードを使う。LOADLIN.X と媒体の検証とは別。
起動失敗時の `!` は独自の致命例外マーカー。成功の印ではない。

## 想定する起動媒体

Human68k の `LOADLIN.X` がファイルを RAM にロードしてから Linux に移る。
Linux 移行後に Human68k へ戻る機能はない。再起動はリセットを使用する。

- FD: 1.2 MB × 2 枚に分割した Linux イメージを読み込む。
- SCSI: ID 0 を小さな Human68k 起動用 HDD にし、ローダーとイメージを置く。
- ID 1 以降: 将来の Linux 用独立ディスク。既存 HDD のパーティション変更は行わない。
- ext2 / ext4 は SCSI ドライバー移植後に評価する。

## 記録

- [全体 Issue とマイルストーン](https://github.com/j3tm0t0/linux-pro68k-private/issues/1)
- [起動シリアルログ](logs/README.md)
- `docs/issue-plan.json`: 各段階の作業と完了条件。

起動時間は、24 MHz の設定とエミュレータ内時間を確認してから測定する。
現在の失敗ログからシェル起動時間を推定しない。

## 一次資料

- [Linux m68k](https://github.com/torvalds/linux/tree/master/arch/m68k)
- [NetBSD/x68k SCC](https://github.com/NetBSD/src/blob/trunk/sys/arch/x68k/dev/zs.c)
- [NetBSD/x68k MFP](https://github.com/NetBSD/src/blob/trunk/sys/arch/x68k/dev/mfp.c)
- [XEiJ](https://stdkmd.net/xeij/)
- [Palm の 68000 noMMU 移植事例](https://github.com/jsmemfault/uclinux)

カーネル改変・ローダー・検証ツールのライセンスは GPL-2.0。
Human68k、ROM、XEiJ 本体は同梱しない。Linux、BusyBox、libc などの
第三者ソフトウェアは各プロジェクトのライセンスに従う。

## このリポジトリについて

開発中の作業リポジトリから、ソース、スクリプト、文書を節目ごとにまとめて公開している。
シリアルの生ログ (`logs/`) は含めていない。文書の中の `logs/` への参照は、この公開版では読めない。
検証記録の JSON などにあった作業環境の絶対パスは、`<project-root>` と `~` に置き換えた。
Issue、PR、Wiki へのリンクは非公開の作業リポジトリ (`linux-pro68k-private`) を指す。
