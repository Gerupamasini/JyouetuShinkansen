# Windows の PC で開発する

GitHub を使わずに、PC の中だけで開発を続けるための手順です。コマンドは PowerShell に 1 つずつ貼り付けます。
空き容量は 10 GB ほど要ります（作業を並行させるときは、1 つにつき約 1 GB を足します）。

## 1. 道具を入れる

```powershell
winget install --id Git.Git -e
```

```powershell
winget install --id Python.Python.3.13 -e
```

```powershell
winget install --id OpenJS.NodeJS.LTS -e
```

```powershell
winget install --id Anthropic.ClaudeCode -e
```

Python は 3.13 にします（Blender の部品 `bpy` が 3.13 専用です）。

日本語の文字化けやエラーを防ぐ設定をします。1 度だけで済みます。

```powershell
setx PYTHONUTF8 1
```

ここで PowerShell を閉じて、開き直します。

## 2. ファイルを PC に移す

OneDrive や Google ドライブの同期フォルダの中には置かないでください。Git の履歴が壊れることがあります。

```powershell
git clone https://github.com/Gerupamasini/JyouetuShinkansen.git C:\dev\JyouetuShinkansen
```

```powershell
cd C:\dev\JyouetuShinkansen
```

すべてのブランチと履歴が入ります。まだ取り込んでいない作業は `git branch -r` で一覧でき、`git switch <ブランチ名>`（先頭の `origin/` は付けない）で開けます。

## 3. 動かす

```powershell
python tools/serve.py
```

http://localhost:8000/ を開きます。three.js も同梱しているので、ネットワークがなくても動きます。
プログラムやモデルを直したら、`Ctrl+C` で止めて、もう一度実行します。

同じ Wi-Fi のスマホから開くとき（Windows の確認が出たら「プライベート ネットワーク」だけを許可します）:

```powershell
python tools/serve.py --lan
```

テスト:

```powershell
node --test tests/sim/*.test.mjs
```

## 4. 車両を作り直す

```powershell
python -m pip install bpy numpy scipy pillow shapely
```

```powershell
python blender/e5/export.py
```

ほかの説明に出てくる `python3` は、Windows では `python` と読み替えます。
文字の書体は `blender/fonts/` に入れてあるので、別に入れる必要はありません。

## 5. Claude Code で作業する

```powershell
cd C:\dev\JyouetuShinkansen
```

```powershell
claude
```

スマホから指示するときは、代わりに次を動かしたままにします。PC はスリープしないようにしておきます。

```powershell
claude remote-control
```

## 6. バックアップ

PC が壊れると履歴ごとなくなるので、外付けドライブに控えを置きます（`E:` は、そのドライブの文字に替えます）。

はじめに 1 度だけ:

```powershell
git clone --mirror https://github.com/Gerupamasini/JyouetuShinkansen.git E:\backup\JyouetuShinkansen.git
```

```powershell
git remote add backup E:\backup\JyouetuShinkansen.git
```

そのあとは、作業の区切りごとに（コミットしたものだけが入ります）:

```powershell
git push backup --all
```

`dubious ownership` と出たら、ドライブの形式（exFAT など）が原因です。次を 1 度だけ実行します。

```powershell
git config --global --add safe.directory E:/backup/JyouetuShinkansen.git
```

PC に戻すときは、控えから複製します。

```powershell
git clone E:\backup\JyouetuShinkansen.git C:\dev\JyouetuShinkansen
```

GitHub のリポジトリは、PC で動くことと控えができたことを確かめるまで消さないでください。
