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

2026-11-15: XEiJ の MC68000・12 MB・24 MHz で Linux 7.3.4 と BusyBox のシリアル操作を確認。uname、procfs、CPU・RAM 情報、RAM ファイルの読み書きの統合テストが成功。FD 1.2 MB 2 枚と SCSI ID 0 の Human68k から LOADLIN.X 経由で起動。78125 bps 設定、エミュレータ試験の入力間隔は 150 ms。実機は未確認。

## 記事と証跡

[ミッションログ形式の記事下書き](https://github.com/j3tm0t0/linux-pro68k-private/wiki/Mission-Log)。成功ブートのシリアル全ログ、スクリーンショット、24 MHz の起動計測条件と結果を保存する。

## 画面と標準キーボード

- [ ] [M7 画面コンソールと標準キーボード](https://github.com/j3tm0t0/linux-pro68k-private/issues/31)

実装と検証の PR: #30。画面・キーボードの調査 PR: #36。マージはまだ行っていない。
