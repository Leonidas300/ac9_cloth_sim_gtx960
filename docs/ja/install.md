---
title: インストールと前提 🎦
sidebar_position: 2
---

# インストールと前提 🎦

## インストール

### Extensionsから入れる（おすすめ） {#extensions-install}

<iframe class="manual-video" width="640" height="360" src="https://www.youtube.com/embed/6aKtait1tNY?cc_load_policy=1&amp;cc_lang_pref=ja&amp;hl=ja&amp;playsinline=1" title="AC9 Cloth Sim のインストール動画（日本語）" loading="lazy" referrerpolicy="strict-origin-when-cross-origin" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" allowfullscreen></iframe>

[YouTubeで動画を開く](https://youtu.be/6aKtait1tNY)

**[インストール用リンクを開く](installation.md)**

1. Blender 5.2を開き、プリファレンスでオンラインアクセスを許可します。
2. 導入ページの本体のボタンをBlenderへドラッグ＆ドロップします。複数のBlenderを入れているときは、5.2 の窓へ落とします（5.2 より前のバージョンには入りません。[困ったとき](troubleshooting.md#blender-version)）。
3. 配布元が未登録なら追加を確認し、同じボタンをもう一度ドラッグします。
4. 本体をインストールし、アドオン設定の「**物理エンジンを入れる**」から、対応する物理エンジン（Newton と、その土台の Warp）を追加します。
5. 以後の更新はBlenderの拡張機能の画面に届きます。対応する物理エンジンが変わらない本体更新では、物理エンジンを再ダウンロードしません。全部入りZIPで入れた旧環境からの自動移行は行いません。

### 物理エンジンを入れる {#runtime-install}

本体の導入後、プリファレンスの「アドオン」でAC9 Cloth Simの設定を開き、「**物理エンジンを入れる**」を押します。本体と同じ配布元から、対応する物理エンジンを導入します。

導入後の確認中は、プリファレンスを閉じて型紙作成・配置を始められます。シミュレーションの高速起動がオンのときは、確認に続いて初回の計算準備を進めます。準備中は型紙と3Dのビューに青い「初回準備中」と経過時間が表示され、シミュレートは使えません。準備が終わると青い表示が消え、シミュレートを使える状態に戻ります。

### ZIPから手動で入れる

1. Blender **5.2**（5.2.x のどのバージョンでも）を使います。配布版は5.2より前のBlenderには入りません。
2. [最新のRelease](https://github.com/openfashion-labs/ac9_cloth_sim/releases/latest)のAssetsから全部入りZIP（`ac9_cloth_sim-<バージョン>-full.zip`）をダウンロードします。**解凍しません**。手動で入れた場合、更新は自動で届きません。
3. 「編集」→「プリファレンス」（Edit → Preferences）の「アドオン」（Add-ons）を開きます。
4. 右上の **∨** →「Install from Disk…」（ディスクからインストール…）からZIPを選び、インストールします。
5. **AC9 Cloth Sim** が有効になっていることを確認します。

![ディスクからインストール](img/install_from_disk.png)

### 導入後の確認と更新

- 3Dビューポートで **N** を押し、サイドバーの「AC9 Cloth Sim」タブを確認します。
- 更新後は**Blenderを終了して起動し直します**。古い部品が残る場合があるためです。F3のReload Scriptsで止まる場合も再起動します。
- 日本語化はPreferences → Interface → Translation → Languageで日本語を選びます。一部の表記は英語のままです。
- 初回の計算はGPUの準備に時間がかかります。待ち時間はパソコンによって異なります。

## 動作環境とGPUの確認範囲

- Windows 64ビット、Blender 5.2（5.2.x のどのバージョンでも）、空き容量約1 GB。Macは対象外です。
- Blender は 5.2.3 以降をお勧めします。5.2.0〜5.2.2 では、Blender の不具合で、拡張機能の画面の「Update All」を押すと物理エンジンが消えることがあります。そのときは AC9 Cloth Sim が自動で戻し、終わると知らせます（少し待ちます）。
- NVIDIA GeForce RTX 20・30・40・50シリーズ向けにGPUプログラムのビルドを確認しています。実機で動作確認したのはRTX 50シリーズです。
- GTX 10・16シリーズなど非RTXのNVIDIA GPUと、NVIDIA以外のGPUは対象外です。非RTX機での動作は未検証です。
- 最新のドライバーを使います。古い場合は計算開始時に更新案内が出ます。NVIDIA AppまたはNVIDIA公式サイトから更新してください。
- GPU名はタスクマネージャーの「パフォーマンス」→「GPU」で確認できます。
- α版のため、保存した.blendを次のバージョンで開けない場合があります。

## 計算の前提

**「Newton の Python」は通常、空欄のまま使います。** Extensions経由では追加した物理エンジン、全部入りZIPでは同梱部品を使います。開発者が独自のPython環境を指定する設定とは別です。

WindowsとNVIDIA GeForce RTX 20・30・40・50シリーズを対象としています。GPU名はWindowsのタスクマネージャーの「パフォーマンス → GPU」で確認できます。導入・起動時にドライバー更新やGPU非対応の案内が出た場合は、その表示を確認してください。

## 物理エンジンの導入・復旧・更新 {#runtime}

| 状態・目的 | 操作 |
|---|---|
| Extensionsで本体だけを入れた | アドオン設定の「物理エンジンを入れる」で対応する部品を追加します |
| 復旧が必要と表示された | Blenderを再起動し、アドオン設定の「物理エンジンを復旧」を押します。導入済み部品から欠けたファイルを戻します |
| 復旧できない | 表示された案内を控え、配布元の手順で物理エンジンを入れ直します。共有Python部品のフォルダーを手で削除しないでください |
| 本体を更新する | Extensionsで入れたものは拡張機能の管理画面で更新を確認します。ZIP導入では新しい全部入りZIPを入れ直します。どちらも更新後に再起動します |
| 物理エンジンも更新する | 配布案内で対応するバージョンを確認します。同じ物理エンジンを使える本体更新なら、部品を毎回ダウンロードし直す必要はありません |

最初の準備には時間がかかることがあります。「AC9 シミュレーション」の状態表示が進んでいる間は、繰り返し開始ボタンを押さず待ちます。高速起動や保存先の設定は[アドオン設定一覧](preferences.md)を参照してください。

### 使わなくなったとき {#uninstall}

作品を保存してシミュレートを止めます。「編集 → プリファレンス → エクステンションを入手」のインストール済み一覧から、本体の削除操作を使います。分離した物理エンジンも不要なら同じ管理画面で削除します。一時的に使わないだけなら本体を無効化できます。作品やフレームの整理は、拡張の削除とは別に[保存・バックアップ](saving.md#cache)で確認します。

拡張の管理方法は[Blender公式マニュアル](https://docs.blender.org/manual/en/5.0/editors/preferences/extensions.html)も参照できます。

## 最初にしておくこと

作品を保存し、「[使い始める前に](before-start.md)」へ進みます。データを移すときの詳しい説明は「[保存・フレーム・バックアップ](saving.md)」にあります。アバターはまっすぐ立ち、正面が−Yを向くものを使います。
