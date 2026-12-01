# /data: Linux のデータディスク (#79)

68000 版 (noMMU) の既定のビルドは、SCSI の別ディスクを ext2 として `/data` に mount し、書いたファイルを電源を切った後も残す。

## 仕組み

- **書き込める ID はカーネルで一つだけ。** 既定は ID 4 (実機の BlueSCSI で moto が Linux 用に割り当てた ID)。ビルド時に `PRO68K_SCSI_WRITE_ID=1〜6` で変え、`0` で全部読み取り専用にする。カーネルのコマンドライン `x68k_scsi_write_id=N` になる。ID 0 (Human68k の起動ディスク) はどの設定でも書けない。それ以外の ID は MODE SENSE で書き込み禁止と報告し、WRITE も拒否する。
- **mount するのはラベルを確かめたディスクだけ。** `/init` が `/dev/sd?` を順に見て、ext2 のマジック (バイト 1080 の `53 ef`) とボリュームラベル `pro68k-data` (バイト 1144) が両方あるディスクを一つだけ `/data` に mount する。書き込める ID 以外のディスクにラベルがあれば、読み取り専用で mount される。見つからない、mount できないときは `/data` を作らず (消して) そのまま起動を続ける。
- 終了時は inittab の `::shutdown:/bin/umount -a -r` が `poweroff`、`reboot`、前面の電源スイッチのどれでも走る。
- ID の割り当てを取り違えても、ラベルの無いディスクは mount せず、書き込める ID 以外には書かない。

## データディスクを作る

```sh
scripts/docker-exec.sh python3 /project/scripts/make-data-disk.py   # artifacts/pro68k-ext2-data.hds (8 MiB) と .json
```

ext2、1 KiB ブロック、256 バイト inode、ジャーナルなし、ラベル `pro68k-data`。先頭 16 バイトに XEiJ の `X68SCSI1` ヘッダを書く (ext2 は先頭 1024 バイトを使わない)。既存のファイルは上書きしない。大きさは `--mib` で変える。実機の読み出しは 1 MB に約 4 分かかった (#88) ので、小さくしてある。

## ビルドの種類

| 種類 | 作り方 | 中身 |
| --- | --- | --- |
| 既定 (SCSI 起動用) | `build-userland.sh`、`build-kernel.sh` | ext2、vi、sha256sum、sync、`/data` の自動 mount、書き込める ID 4 |
| FD 版 | 両方に `env PRO68K_STORAGE_PROFILE=baseline` | ext2 と vi なし。linux.bin が FD 2 枚に入る大きさ (2,390,000 バイト以下) を保つ。`/data` は作られない |

既定の linux.bin は FD 2 枚に入らないので、`make-media.py` を `--hdd-only` なしで実行するとエラーになる。BusyBox の設定を変えたときは `make -C /work/buildroot O=/work/buildroot-out busybox-dirclean` を先に実行する。

## 既知の制限

- Linux 上に fsck が無い。リセットボタンや異常終了の後は、ext2 が未チェックのまま mount される。必要ならホストで `e2fsck` をかける。
- Linux の ext2 ドライバは 2038 年問題のため非推奨扱い (`docs/ext2-storage.md`)。
- 実機 XVI での書き込みは #79 で確かめた (`logs/2026-11-data-disk/README.md` の「実機 XVI」。書いたファイルを、電源を入れ直した後に読み、試験後のディスクを `e2fsck -fn` で確かめた)。

## 検証

`logs/2026-11-data-disk/` を参照。
