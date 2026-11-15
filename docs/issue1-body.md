# X68000 シリーズで最新 Linux を動作させる

対象: Compact XVI REDZONE 相当の MC68000、MMU なし、RAM 12 MB、24 MHz。初期目標は XEiJ 上でシリアルから BusyBox を操作すること。

## マイルストーンとサブイシュー

- [ ] [M1](https://github.com/j3tm0t0/linux-pro68k-private/issues/2)
- [ ] [M2](https://github.com/j3tm0t0/linux-pro68k-private/issues/6)
- [ ] [M3](https://github.com/j3tm0t0/linux-pro68k-private/issues/11)
- [ ] [M4](https://github.com/j3tm0t0/linux-pro68k-private/issues/16)
- [ ] [M5](https://github.com/j3tm0t0/linux-pro68k-private/issues/21)
- [ ] [M6](https://github.com/j3tm0t0/linux-pro68k-private/issues/26)

GitHub の Sub-issues にマイルストーン → 実装・検証タスクの 2 階層を登録済み。各 Issue に完了条件と依存関係を記載。

## 起動媒体

- 1.2 MB FD 2 枚、または SCSI ID 0 の小さな Human68k 起動 HDD。
- Human68k の `LOADLIN.X` から Linux と initramfs を RAM にロード。
- SCSI ID 1 以降の Linux 用ディスクと ext2／ext4 は後続段階。既存 HDD のパーティション変更はしない。

## 検証状況

2026-11-15: XEiJ の MC68000・12 MB 構成で Linux 7.3.4 の RAM 認識、MFP タイマー、SCC TTY 初期化、および `/bin/sh` 起動の試行まで確認。BusyBox のプロンプトは未到達で、ユーザーランドへの引き継ぎを調査中。

## 記事と証跡

[ミッションログ形式の記事下書き]((非公開のページ))（Pages の閲覧権限が必要）。成功ブートのシリアル全ログ、スクリーンショット、24 MHz の起動計測条件と結果を保存する。
