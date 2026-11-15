#!/usr/bin/env python3
"""Register the user-requested milestone -> task hierarchy under issue #1.
Retain receipts after every API call so an interrupted run can resume safely.
"""
import json, pathlib, subprocess
ROOT=pathlib.Path(__file__).resolve().parents[1]
REPO='repos/j3tm0t0/linux-pro68k'
receipt=ROOT/'docs/issue-receipts.json'
state=json.loads(receipt.read_text()) if receipt.exists() else {'milestones':{},'issues':{},'relations':[]}
def save(): receipt.write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n')
def api(path,data=None):
 args=['gh','api',REPO+'/'+path]
 if data is not None: args+=['--method','POST','--input','-']
 p=subprocess.run(args,input=json.dumps(data,ensure_ascii=False) if data is not None else None,text=True,capture_output=True)
 if p.returncode: raise RuntimeError(p.stderr)
 return json.loads(p.stdout)
def issue(key,title,body,milestone=None):
 if key in state['issues']:return state['issues'][key]
 d={'title':title,'body':body}
 if milestone:d['milestone']=milestone
 r=api('issues',d); state['issues'][key]={'number':r['number'],'id':r['id'],'url':r['html_url']};save();print(f"#{r['number']} {title}",flush=True);return state['issues'][key]
def link(parent,child):
 pair=[parent,child['number']]
 if pair in state['relations']:return
 api(f'issues/{parent}/sub_issues',{'sub_issue_id':child['id']});state['relations'].append(pair);save()
phases=[
('M1','再現可能な 68000 noMMU ビルド環境',
 'MC68000 専用のカーネル・libc・BusyBox を、保存したソース版と設定から再生成できる状態にする。',
 '新しい Docker ボリュームから成果物を生成でき、CPU と noMMU 設定、出典とバージョンが追跡できる。',[
 ('ソース版と依存関係を固定する','Linux 7.3.4、Buildroot のコミット、BusyBox と uClibc の版、参照資料を記録する。取得スクリプトにはチェックサム検証を入れる。最新安定版への追従方針も記載する。','固定したソースを取得・検証でき、取得先とライセンスが README から追える。'),
 ('Docker でクリーンビルドを再現する','macOS のファイル名制約を避け、Linux のソースと中間成果物は専用ボリュームへ配置する。ホスト固有のパスを設定可能にする。','空のビルドボリュームからツールチェーン、カーネル、rootfs を作れる。'),
 ('68000 用 libc と BusyBox を検証する','MMU なし、ソフトウェア浮動小数点、68000 命令、bFLT と分離データを整合させる。68020 用ライブラリの混入を防ぐ。現状は BusyBox バイナリ生成済み、実行検証は M3。','実行形式・ヘッダー・逆アセンブルで CPU と ABI を確認でき、M3 の起動に使える。')]),
('M2','X68000 BSP でシリアルへ Linux 起動ログを出す',
 '68000・RAM 12 MB の X68000 に必要な起動、例外、割り込み、タイマー、SCC を実装する。現状は XEiJ で RAM、タイマー、TTY 初期化ログまで到達。',
 'XEiJ の MC68000・12 MB 設定で、Linux の初期化が進み、SCC コンソールと周期タイマーが継続して動作する。',[
 ('RAM 配置と 68000 例外フレームを実装する','RAM 0〜12 MiB、ベクターテーブル、カーネル配置、6 バイトのハードウェア例外フレームと Linux 内部フレームの変換を整理する。','タイマー割り込みとシステムコールの復帰時にスタックが壊れないことを確認できる。'),
 ('MFP の割り込みと 100 Hz タイマーを動かす','他デバイスの割り込みを停止し、MFP タイマー C を Linux の tick とクロックソースへ接続する。','jiffies と uptime が進み、CPU キャリブレーションが完了し、不要な割り込みで停止しない。'),
 ('SCC-A のコンソールと TTY 入出力を実装する','RS-232C は 9600 bps、8N1、フロー制御なしを初期値とする。早期ログ、TTY 登録、ポーリング受信、ユーザーランドからの読み書きを対応させる。','起動ログが保存でき、M3 のシェルから文字の送受信ができる。'),
 ('68000 の整列例外を診断し修正する','例外時のフレームとレジスターを取得し、逆アセンブルで奇数アドレスの word/long アクセスを特定する。percpu 配列と device_attach_data の回避策は実装済み。','起動を阻害する例外を解消し、各修正の原因と再現ログを残す。')]),
('M3','BusyBox のシェルをシリアルで操作する',
 '最初の到達目標。ディスクドライバーに依存しない initramfs から BusyBox を起動し、実際にコマンドを実行する。',
 'XEiJ の MC68000・12 MB でシリアルのプロンプトが出て、uname、ファイル読み書き、プロセス起動が成功する。',[
 ('initramfs と初期コンソールを構成する','/dev/console、/dev/null、/bin/sh、初期化スクリプト、proc と sysfs を最小限に構成する。BusyBox の必要 applet を選び、FD 2 枚の容量も考慮する。','rootfs が展開され、PID 1 が適切な標準入出力で動く。'),
 ('bFLT のロードとユーザーモード開始を修正する','BusyBox のリロケーション、データ基準レジスター、システムコール、例外復帰、noMMU のプロセス開始を実行ログとメモリで検証する。現状はカーネル初期化後の例外を調査中。','BusyBox /bin/sh がプロンプトを出して入力を待つ。'),
 ('シェルと主要 applet のスモークテストを作る','シリアルから echo、uname、cat /proc/cpuinfo、cat /proc/meminfo、ls、ファイルの作成と読み出し、外部 applet の実行を確認する。','チェックを自動実行して結果とシリアルログを保存できる。'),
 ('12 MB でのメモリ使用量を測る','カーネル、initramfs、展開後 rootfs、BusyBox プロセス、空き RAM を測る。物理連続メモリ不足も確認する。','シェル起動後のメモリ内訳が記録され、簡単なコマンド実行を繰り返せる。')]),
('M4','LOADLIN.X から FD 2 枚と SCSI ID 0 で起動する',
 'Human68k でファイルを読み込んで Linux に引き継ぐ。FD 1.2 MB × 2 枚、または小さな Human68k 用 SCSI ID 0 を使う。既存 HDD のパーティション変更は行わない。',
 'エミュレータのメモリ注入に頼らず、両方の媒体から LOADLIN.X 経由で BusyBox を操作できる。',[
 ('Human68k 用 LOADLIN.X を完成させる','引数、メモリ確保、ファイル読み込み、エラー表示、重なりを考慮した RAM コピー、割り込み停止と引き継ぎを実装する。ローダーはコンパイル済み、起動経路の検証は未完了。','Human68k から実行し、Linux のエントリーへ正しく制御が移る。'),
 ('1.2 MB FD 2 枚のイメージを生成する','FD 0 に最小 Human68k と LOADLIN.X、カーネル前半を置き、FD 1 に後半を置く。双方を読み込んでから引き継ぐ。各イメージの容量を検査する。','2 台の FDD に挿入した状態から Linux シェルまで起動できる。'),
 ('SCSI ID 0 の小さな起動 HDD を生成する','Human68k、LOADLIN.X、Linux イメージを ID 0 に置く。ID 1 以降は将来の Linux データ用として独立させる。','ID 0 の HDD だけでブートし、RAM 内の BusyBox まで到達する。'),
 ('起動失敗時の表示とリセット手順を整える','メモリ不足、ファイル欠落、イメージ不正、FD 読み取り失敗を Linux 引き継ぎ前に検出する。対応 RAM 配置と既知の制限を文書化する。','誤った入力で状態が説明され、リセットを含む再試行手順が分かる。')]),
('M5','24 MHz の起動計測と記事用の成果物を公開する',
 '成功した起動を再現し、シリアルログ、スクリーンショット、24 MHz の起動時間、ビルド手順と記事下書きを揃える。',
 'FD と SCSI の検証条件、測定結果、生ログ、画像と再現手順が GitHub と記事から参照できる。',[
 ('XEiJ の再現テストを整備する','MC68000、MMU なし、12 MB、24 MHz を実際のエミュレータ状態で確認する。ユーザーの設定とディスクを変更しない専用テスト環境を使う。','専用スクリプトで同じ構成と検証手順を再現できる。'),
 ('24 MHz の起動時間を媒体別に測る','ローダー開始→シェル操作可能、および Linux 制御開始→シェル操作可能を区別する。ホスト実時間と XEiJ 内の時刻を併記し、FD と HDD を別に測る。','測定開始・終了条件、試行回数、CPU 設定、ログと結果が記録される。'),
 ('起動シリアルログとスクリーンショットを保存する','成功したブートの全シリアルログ、uname と CPU・RAM 情報、XEiJ とシリアル端末のスクリーンショットを保存する。失敗ログは原因説明に必要なものを抜粋する。','記事に表示する起動ログと画像が実測データに対応し、成果物のパスと条件が明記される。'),
 ('README と記事下書きを更新する','ビルドと起動の手順、LOADLIN.X の仕組み、68000 の例外と整列問題、FD／SCSI 構成、計測結果と制限を整理する。記事: https://github.com/j3tm0t0/linux-pro68k-private/wiki/Mission-Log','別環境で手順を追える README と、起動ログ・スクショを含む記事下書きがある。')]),
('M6','SCSI ID 1 以降を Linux の永続ストレージにする',
 '初期シェル起動の後続段階。ID 0 の Human68k 起動環境を保持し、別の SCSI ターゲットを Linux から利用する。',
 'XEiJ 上で ID 1 以降の独立したテストディスクを Linux が認識し、選定したファイルシステムで読み書きを継続できる。',[
 ('内蔵 SCSI コントローラーのドライバーを移植する','Compact XVI の SCSI ハードウェア、割り込み、DMA または PIO を調査する。初期 bring-up は PIO を候補とし、既存 Linux ドライバーと NetBSD の実装を参照する。','ID 0 と ID 1 以降を識別でき、指定したテストターゲットでブロック読み出しが成功する。'),
 ('独立した Linux 用 SCSI ディスクを認識する','パーティション変更を避け、ID 1 以降の別ディスクイメージを使う。ディスク全体を FS にする方式と必要な構成を文書化する。','Human68k 起動ディスクを保持したまま、Linux 用ディスクを明示して扱える。'),
 ('ext2 と ext4 の利用条件を比較して実装する','12 MB の RAM、68000 の CPU 負荷、カーネルサイズ、ジャーナル有無を考慮して FS を選ぶ。ext4 は候補であり現時点では未対応。','選定理由が記録され、テストディスクへの作成・書き込み・再起動後の読み出しが成功する。')])]
phases.append(('M7','画面コンソールと標準キーボードを使う',
 'シリアルを診断経路として保持したまま、標準テキスト VRAM と標準キーボードで Linux のコンソールを使う。',
 'XEiJ の画面に Linux と BusyBox を表示し、標準キーボードからコマンドを操作できる。',[
 ('テキスト VRAM と表示モードを調査する','Compact XVI のテキスト VRAM、CRTC、パレット、画面モード、書き込み保護を一次実装と資料で確認する。最初は Human68k から引き継ぐ表示モードを候補とする。','RAM と I/O を破壊しない表示仕様と、最小実装のレジスター設定を文書化する。'),
 ('フレームバッファと画面コンソールを実装する','標準テキスト VRAM を使う最小 fbdev ドライバーと fbcon を追加する。最初は固定モードと読みやすい英数字フォントを対象とする。','Linux の起動ログと tty の文字が画面に表示され、改行とスクロールが動く。'),
 ('MFP USART の標準キーボード入力を実装する','キーボードの受信経路、スキャンコード、make/break、修飾キー、リピートを調査し Linux input に接続する。','英数字、Enter、Backspace、Shift、Ctrl を入力でき、押下と解放が対になる。'),
 ('ローカルコンソールのシェル操作を検証する','XEiJ で画面と標準キーボードからシェルを操作する。シリアル併用、コンソール切替、起動メモリ使用量を確認しスクリーンショットを保存する。','画面とキー入力でコマンドが成功し、シリアル診断を保持したログと画像を Wiki に掲載できる。')]))
(ROOT/'docs/issue-plan.json').write_text(json.dumps(phases,ensure_ascii=False,indent=2)+'\n')
prev=None
for key,title,scope,done,tasks in phases:
 mt=f'{key} {title}'
 if key not in state['milestones']:
  r=api('milestones',{'title':mt,'description':scope});state['milestones'][key]=r['number'];save()
 milestone=state['milestones'][key]
 dep=('M2 の機種初期化と M3 のシェル起動に依存。SCSI 永続化を待たず並行して進められる。' if key=='M7' else (f'前段階: #{prev}。' if prev else '後続マイルストーンのビルド基盤。'))
 body=f'親: #1\n\n## 目的\n\n{scope}\n\n## 完了条件\n\n{done}\n\n## 依存関係\n\n{dep}\n\n配下の実装・検証タスクは GitHub の Sub-issues で管理する。'
 parent=issue(key,mt,body,milestone);link(1,parent)
 for j,(tt,desc,accept) in enumerate(tasks,1):
  child=issue(f'{key}.{j}',tt,f'親マイルストーン: #{parent["number"]}\n全体: #1\n\n## 作業\n\n{desc}\n\n## 完了条件\n\n{accept}',milestone)
  link(parent['number'],child)
 prev=parent['number']
print('Registered',len(state['issues']),'issues;',len(state['relations']),'relationships.',flush=True)
