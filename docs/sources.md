# ソース、固定版、ライセンス

採用版の台帳は [sources.lock.json](sources.lock.json)。2026-11-16に既存の
クリーンビルド環境と照合したもので、「その時点の最新版」を意味しない。
現在の版は変更せず、取得先、チェックサム、ライセンス文書をここから追えるようにする。

## 採用しているソース

| 用途 | 固定版 | 取得元・根拠 | ライセンス文書 |
|---|---|---|---|
| 起動するLinuxカーネル | 7.3.4 | [kernel.org tarball](https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.3.4.tar.xz)、台帳のSHA-256 | `COPYING` → `LICENSES/preferred/GPL-2.0`、`LICENSES/exceptions/Linux-syscall-note`。個別ファイルも参照 |
| ビルド定義・パッチ | Buildroot `e6f2bd40ef8acfd22d8e3840eb21341857a5bede` | [固定コミット](https://github.com/buildroot/buildroot/tree/e6f2bd40ef8acfd22d8e3840eb21341857a5bede) | [COPYING](https://github.com/buildroot/buildroot/blob/e6f2bd40ef8acfd22d8e3840eb21341857a5bede/COPYING)、原則GPL-2.0-or-later。例外・パッケージのパッチは個別条件 |
| シェル・小さなコマンド群 | BusyBox 1.38.0 | [公式配布](https://www.busybox.net/downloads/busybox-1.38.0.tar.bz2)、Buildroot `package/busybox/busybox.hash` | `LICENSE` (GPL-2.0-only)、同梱bzip2部分は `archival/libarchive/bz/LICENSE` |
| ターゲットlibc | uClibc-ng 1.0.59 | [公式配布](https://downloads.uclibc-ng.org/releases/1.0.59/uClibc-ng-1.0.59.tar.xz)、`package/uclibc/uclibc.hash` | `COPYING.LIB` (LGPL-2.1-or-later) |
| ユーザーランド用GCC | 15.3.0 | [GNU配布](https://ftp.gnu.org/gnu/gcc/gcc-15.3.0/gcc-15.3.0.tar.xz)、`package/gcc/gcc.hash` | `COPYING`、`COPYING3`、`COPYING.LIB`、`COPYING3.LIB`。ターゲットruntimeは `COPYING.RUNTIME` のGCC Runtime Library Exceptionも参照 |
| ユーザーランド用binutils | 2.46.1 | [GNU配布](https://ftp.gnu.org/gnu/binutils/binutils-2.46.1.tar.xz)、`package/binutils/binutils.hash` | `COPYING`、`COPYING3`、`COPYING.LIB` |
| bFLT変換 | elf2flt 2024.05 | [upstream tag](https://github.com/uclinux-dev/elf2flt/tree/v2024.05)、`package/elf2flt/elf2flt.hash` | `LICENSE.TXT` (GPL-2.0-or-later) |
| libcビルド用Linux headers | 6.12.117 | [kernel.org tarball](https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.12.117.tar.xz)、`linux/before-6.17/linux-headers.hash` | Linuxの `COPYING` とsyscall note |

Buildrootは **2026.11-rc1に続く開発スナップショット**で、安定リリース名での固定ではない。
GCC、binutils、headersの選択は `configs/buildroot.config` とこの固定コミットの
既定値から決まる。`6.12.117` はlibcを作るときのUAPI headersであり、実際に
起動しているカーネル `7.3.4` と区別する。

この表はコアソースの台帳。その他のホスト用ビルド依存関係や各ライセンスファイルの
ハッシュも、固定Buildroot内の各 `package/*/*.hash` と `.mk` に記録されている。
台帳のライセンス欄はソースパッケージの情報であり、個々のファイルや最終イメージの
構成を一つのライセンスへまとめるものではない。

## 取得と検証

`scripts/setup-build.sh` はLinux tarballをSHA-256で検査してから展開し、
Buildrootを指定コミットへcheckoutする。既存ディレクトリにも
`scripts/verify-source-pins.py` を実行し、HEAD、Linuxツリーの版、コアソースのハッシュ定義を
台帳へ照合する。Linuxの取得アーカイブが残っている場合はそのSHA-256も再検査する。別コミットなら停止する。既存ツリーを無断resetしない。

Buildrootの通常ビルドでは、選んだパッケージのダウンロードが対応する `.hash`
で検証される。キャッシュ済みのコアアーカイブも読み直して確認する場合は、担当環境で:

```sh
scripts/docker-exec.sh python3 /project/scripts/verify-source-pins.py /work/buildroot \
  --downloads /work/buildroot/dl --linux-tree /work/linux-7.3.4 \
  --linux-archive /work/linux-7.3.4.tar.xz
```

これはGitのベースコミットと6個のコアソースのハッシュ定義／アーカイブ、および
起動カーネルtarballの検査。全ホスト依存関係や改変済みソースの全ファイルを検査する
コマンドではない。`patch-buildroot.py`、`patch-kernel.py`、`fix-crt.sh` による
ローカル変更はGitでレビューし、生成物の設定・ハッシュ・起動結果も保存する。
Buildrootの版文字列に付く `-dirty` は、このプロジェクトのABIパッチでも生じる。

取得する全パッケージとライセンス資料を集めるときは、担当volumeに対して:

```sh
scripts/docker-exec.sh sh -c 'cd /work/buildroot && make O=/work/buildroot-out source'
scripts/docker-exec.sh sh -c 'cd /work/buildroot && make O=/work/buildroot-out legal-info'
```

成果物は `/work/buildroot-out/legal-info/`。manifest、ライセンス本文、収集された
ソースと、収集できなかった項目の警告を確認する。
[Buildroot公式のlegal-info説明](https://buildroot.org/downloads/manual/manual.html#legal-info)
を参照。これらのmakeターゲットは出力を書き込むため、他担当の共有環境では実行しない。

## 別系統のコンパイラと提供物

- カーネルはDockerのDebian `gcc-m68k-linux-gnu` でビルドする。確認環境はGCC
  `14.2.0-19cross1`、binutils `2.44-3`。上のBuildroot GCC 15.3.0とは別。
- `LOADLINU.X` (#84 までの名前は `LOADLIN.X`) はホストの `m68k-xelf-gcc` (elf2x68k) を使う。
  確認環境はHomebrewの[elf2x68k `20261004`](https://github.com/yunkya2/elf2x68k/tree/20261004)、GCC `13.5.0`。
  bFLT用のelf2fltとHuman68k用のelf2x68kは別の変換ツール。
- `Dockerfile` の `debian:trixie` とaptパッケージ、ホストのelf2x68kは現状では
  digest／パッケージ版を固定していない。ソースピンだけでバイト単位の同一出力を
  保証しない。再現結果にはイメージID、コンパイラ版、生成物ハッシュを添える。
- XEiJ、Human68kのシステムディスク、ROMはこのリポジトリに同梱せず、利用者の
  手元のファイルを指定する。[XEiJ公式](https://stdkmd.net/xeij/)と各提供物の条件を参照。
- このリポジトリ自身のカーネル変更・ローダー・検証ツールのGPL-2.0表記は各ファイルと
  READMEを参照。第三者ソースの条件を上書きしない。

## 最新安定版への追従方針

1. 更新は別Issue／ブランチで行い、まず[kernel.orgのrelease分類](https://www.kernel.org/category/releases.html)
   と公式配布元を確認する。通常のLinux更新候補はstableを用い、rcへ黙って切り替えない。
2. 採用中の版をベースラインとして残す。Linuxの版・取得URL・SHA、BSPパッチの対象、
   Buildrootコミット・既定値・台帳・設定を一組として更新し、変更理由を記録する。
3. 本当に空のvolumeからビルドし、68000／noMMU／bFLT ABI、SCSI／FDの対象起動経路、
   シリアルシェル、画面・標準キーボード・VTを変更範囲に応じて再検証する。
4. 新旧の起動ログ、設定、イメージハッシュを保存し、AstraレビューがOKになってから
   マージする。IssueのDoneはその検証・統合結果に基づく。

自動でlatest URLへ追従する処理は入れない。現在採用している開発版Buildrootも、更新時は
安定版候補と比較し、必要なABI対応と差分が説明できる固定コミットを選ぶ。


## この台帳の確認結果

[sources-validation.json](sources-validation.json) と [検査出力](sources-validation.txt) を参照。
専用の一時コンテナへ、検証済みソースvolumeとこのworktreeを読み取り専用でマウントした。
既存ビルド・エミュレータは変更せず、Gitコミット、LinuxのMakefile版、6個のソース
アーカイブ、起動カーネルtarballを検証した。異常系では別コミット、ハッシュ定義不一致、
破損キャッシュ、異なるLinux版が停止することを確認した。これはソース検査の検証で、
このIssueでカーネル全体の再ビルドや起動試験を再実行したという意味ではない。
