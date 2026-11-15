# Debian Ports m68k stage1

Issue #43。通常のMMUありLinuxでDebianのユーザーランドを動かすための準備。
対象は68060 / 75MHz、低位12MiB + local RAM 128MiB。既存のMC68000 noMMU / bFLT
構成とは別であり、このPRはそちらをDebian対応済みに変更するものではない。

現時点の到達点は**署名検証済みDebianパッケージの展開とinitramfs生成**。
XEiJでの実行、dpkgの設定完了、minbaseのsecond stage、永続rootfsは未到達。
MMUのELF起動・fork検証は別担当の[PR #46](https://github.com/j3tm0t0/linux-pro68k-private/pull/46)
に依存する。

## 配布元と認証

[Debian公式Ports一覧](https://www.debian.org/ports/)はm68kを「other ports」に分類している。
正式stable releaseのarchitectureではなく、今回の配布元はDebian Portsの
`unstable` / codename `sid`。古いインストール記事のパッケージ版やURLをそのまま使わず、
実際の署名付きメタデータで存在を確認した。

認証は次の順で行う。

1. 専用DebianコンテナのAPTで提供される `debian-ports-archive-keyring` を使う。
   今回は `2026.02.04~deb13u1`。配布鍵・keyringのSHA-256を記録する。
2. HTTPSでInReleaseを取得し、gpgvで署名検証。署名が通らなければ終了する。
   `Origin: Debian Ports`、`Suite: unstable`、`Codename: sid`、m68kの掲載、有効期限も確認する。
3. 認証済みReleaseにあるSHA-256でm68k/allのPackages.xzをby-hash URLから取得する。
4. Packagesの依存・版・SHA-256に従って.debをHTTPSで取得し、サイズ・ハッシュ・
   Package/Version/Architectureのcontrol項目を照合してから展開する。

今回の署名鍵fingerprintは `5FFACC4B97F15BF3636639EBC6894E6BB25B9C99`。
Releaseは `Sun, 15 Nov 2026 12:22:55 +0000`、Valid-Untilは
`Sun, 22 Nov 2026 12:22:55 +0000`。
[認証台帳](authentication.json)と[実gpgv出力](../../logs/debian/stage1-signature.log)を参照。
期限切れを無視するオプションや署名検査を無効にする手順は用意しない。
再実行時は有効なReleaseを取り直し、その新しいsnapshotを別の結果として記録する。

## stage1の内容

起点は `dash` と `base-files`。Depends/Pre-Dependsを辿り、仮想awkにはmawkを選んだ。
[パッケージ台帳](stage1-packages.json)には全8個の版・取得相対パス・SHA-256を保存している。

| Package | Version |
|---|---|
| base-files | 14.2 |
| dash | 0.5.12-12 |
| debianutils | 5.24 |
| gcc-16-base | 16.2.0-3 |
| libc-gconv-modules-extra | 2.43-7 |
| libc6 | 2.43-7 |
| libgcc-s2 | 16.2.0-3 |
| mawk | 1.3.4.20260302-2 |

この表と実際の版は台帳を照合する。rootfsには各パッケージの
`/usr/share/doc/<package>/copyright` が含まれる。maintainer scriptsはホストでは
実行しておらず、dpkgを構成済みのDebianインストールとは呼ばない。

ローカルのbootstrap変更はmerged-/usrのbin/sbin/libリンク、`/bin/sh -> dash`、
console/nullデバイスノード、`/init`検証script、`/tmp`のmodeだけ。
`/init`のinterpreter自体がDebian版dashである。

## 再生成

```sh
scripts/setup-debian-rootfs.sh
. build/debian-env.sh
# 出力先が既存なら上書きせず停止する。新しい名前を使う。
docker exec "$PRO68K_DEBIAN_CONTAINER" python3 /project/scripts/debian/prepare-rootfs.py \
  --output /work/stage1-rootfs

docker exec "$PRO68K_DEBIAN_CONTAINER" /project/scripts/debian/pack-rootfs.sh \
  /work/stage1-rootfs /project/artifacts/debian-stage1.cpio
```

`--reuse-metadata`でも署名とValid-Untilは再確認する。初回には付けない。
コンテナ・volumeはworktree固有。担当の既存環境の名前を流用しない。

今回の生成物は担当worktreeの `artifacts/debian-stage1.cpio` (newc、10,117,120 bytes) と
`.cpio.gz`。サイズ・SHA-256は[生成証跡](stage1-build.json)が正本。
生成イメージはGitに含めない。端末出力や起動成功の証拠もまだ作っていない。

## MMU担当への受け渡し

`debian-stage1.cpio`またはディレクトリを担当者の専用環境へコピーし、
`CONFIG_INITRAMFS_SOURCE`で組み込む。gzipした外部initrdを使う場合はRD_GZIP等を確認する。
`rdinit=/init`。`/dev/console`はchar 5,1でcpioに含めてある。

[Debian dashのELF情報](dash-elf.txt)はELF32/MSB、EM_68K、PIE (ET_DYN)、
interpreter `/lib/ld.so.1`、PT_LOAD alignment `0x2000`。
readelfのMachine欄の文字列「MC68000」はgenericなEM_68K表示で、
68000 noMMUで実行できるという意味ではない。
[loader](loader-elf.txt)、[libcのdynamic情報](libc-dynamic.txt)も保存した。
カーネル側はMMU、通常ELF、script、initramfsと、glibcのTLS/FUTEX等のsyscall対応を確認する。

期待する実ログは:

```text
DEBIAN_STAGE1_DASH_START pid=1
... GNU libc / loader version and linked libraries ...
DEBIAN_STAGE1_LOADER_EXIT=0
DEBIAN_DASH_EXEC_OK
DEBIAN_DASH_CHILD_OK
DEBIAN_DASH_WAIT_OK
DEBIAN_STAGE1_EXEC_EXIT=0
DEBIAN_STAGE1_INTERACTIVE
```

これは**期待値**であり、実行していない出力を成功ログへ記入していない。
実際のシリアル生ログ、エミュレータのCPU/MMU/RAM条件、必要なら例外位置をMMU担当から
受け取り、動的loader、fork/exec、子待ち、interactive shellを分けて確認する。
自分で別のGUIを増やさず、MMU担当の一インスタンスを担当者に操作してもらう。

## 次の段階

stage1が動いた後、公式debootstrapのforeign minbaseを準備し、m68k側でsecond stageを
実行する。coreutils・dpkg等が実行でき、package statusが設定済みであることを確認してから
「minbaseが動作」とする。Payloadの展開だけで成功としない。SCSI上の永続rootfsは後続。


## レビュー時の証跡チェック

初回の作業ツリーだけの `git diff --check` は、未追跡だった生出力を検査していなかった。
レビューで `main...fc259db` を検査すると、readelf二ファイルとgpgvログの末尾空白で
exit 2になった。生出力は編集せず、この三ファイルだけに限定した `.gitattributes` で
末尾空白を許容し、PR全体の `git diff --check main...HEAD` をやり直した。
[生成証跡](stage1-build.json)に元の検査範囲、失敗、修正、raw出力のSHA-256を記録している。
パッケージ台帳のSource欄も、SHA-256を再照合した実.debのcontrolから同期した。
これらは検証記録とメタデータの修正で、rootfsのpayloadやinitramfsは変更していない。
MMU担当によるターゲット実行は別のPRの証跡として扱う。
