# 空volumeからのビルド再現 (#4)

既存のビルドvolumeをコピーせず、新規volumeからツールチェーン、rootfs、
Linux、LOADLIN.Xを再生成した。さらに、その成果物を専用SCSI ID 0へ入れ、
Human68k → LOADLIN.X → Linux → BusyBoxをXEiJで確認した。
これは同じ機能を再生成できることの検証であり、バイト単位の再現性の主張ではない。

## 条件と結果

- ビルド開始: 2026-11-15 10:22:17 UTC。起動・操作確認: 2026-11-16。
- ソース: `acb4b0c30d8336ea277d1f828e057cd6e69b0036`。その後のブランチ変更は文書のみ。
- 専用worktree: `.codex/worktrees/clean-build`。
- 新規container / volume: `pro68k-clean-build-issue4`。開始時に同名volumeが存在しないことを検査。
- DockerfileはDebianのビルド用パッケージのみを含む。Dockerのイメージレイヤーキャッシュは使用可能だが、既存のカーネル／Buildroot／ツールチェーン出力は引き継いでいない。
- カーネルGCC: Debian m68k GCC 14.2.0-19。
- ユーザーランドGCC: Buildroot 15.3.0、binutils 2.46.1。
- ローダーGCC: elf2x68k 13.5.0。
- BusyBox: bFLT v4、RAM/GOTPIC。libgccとCRTのsep-data再構築stampを確認。
- Buildrootのversionに付く`-dirty`は、記録されたローカルABIパッチによる。

| 工程 | 終了コード | ホスト実時間 |
|---|---:|---:|
| Docker準備・Linux/Buildroot取得 | 0 | 74.32秒 |
| ツールチェーン・ユーザーランド | 0 | 573.05秒 |
| Linux | 0 | 12.90秒 |
| LOADLIN.X | 0 | 0.23秒 |
| 合計 | | 660.50秒（約11分） |

時刻・終了コード・ツール情報・成果物SHA-256は[clean-build.json](clean-build.json)。
全ビルドログは、このworktreeのignoredな`artifacts/clean-build-logs.tar.gz`へ保存し、
同JSONにハッシュを記録した。ビルド時間はこのホストでの1回の観測値。

## 再実行

新しい専用worktree内で、未使用のcontainer名とvolume名を選ぶ。
既存のcontainer／volumeがある場合は別名を選び、他担当のものを削除しない。
以下は名前の例で、`setup-build.sh`が選択を`build/env.sh`へ保存する。

```sh
PRO68K_CONTAINER=pro68k-clean-check-01 \
PRO68K_VOLUME=pro68k-clean-check-01 \
./scripts/setup-build.sh
./scripts/docker-exec.sh /project/scripts/build-userland.sh
./scripts/docker-exec.sh /project/scripts/build-kernel.sh
make -C bootloader
```

ローダーの生成にはホストのelf2x68kツールチェーンが必要。
Human68k媒体とXEiJは利用者が用意し、`scripts/make-media.py`へ渡す。
Human68kやROMの配布イメージはGitへ追加していない。

## 起動検証

XEiJ 0.26.10.08、MC68000、24MHz、RAM 12MiB、640×480、SCC-A 78125bps。
TCPポートは専用の54371。コピーした512-byte-sectorのテンプレートへ、今回生成した
LOADLIN.XとLinuxを格納した。FDDとHFSは未接続、デバッガーRAM注入は使わない。

`tests/xeij/keyboard-test.py --media`で電源投入し、標準キーボードからのコマンド、
3フォントの端末寸法、ショートカット消費、3つの独立したVTとフォント保持を確認する。
既存の媒体をそのまま使った試験とは区別する。実機検証は含まない。


統合試験は成功。[テスト結果](clean-build-boot-test.txt)、
[シリアル生ログ](../logs/2026-11-16-clean-build-scsi.log)、
[実際の画面](images/clean-build-scsi.png)を保存した。
