# phn_output

Inkscapeで描いたSVG図形をPhun／Algodooのシーンファイル（`.phn`）として保存する拡張機能です。

[紹介・ダウンロード](https://tatt61880.github.io/phn_output/) · [図形の対応表](https://tatt61880.github.io/phn_output/specification.html#table) · [更新履歴と旧版](https://tatt61880.github.io/phn_output/changes.html)

## 使い方

1. 配布ZIPを展開し、`phn_output.py` と `phn_output.inx` をInkscapeの [拡張機能フォルダ](https://tatt61880.github.io/phn_output/specification.html#at_first) に入れます。
2. Inkscapeで [example.svg](codes/example.svg) のコピーを開き、図形を編集します。バネやヒンジは作例からコピーして使えます。
3. 「名前を付けて保存」で `Algodoo scene (*.phn)` を選びます。再編集用のSVGも別に保存してください。

文字を図形として出力したいときは、あらかじめパスに変換してください。交差する複合パスには対応していません。

## 変換処理の確認

[codes/phn_output.py](codes/phn_output.py) が変換本体、[codes/phn_output.inx](codes/phn_output.inx) がInkscapeへの登録情報です。
リポジトリのルートから、Inkscapeを起動せずにテストと変換例の出力を試せます。

```sh
cd codes
python3.12 -B phn_output.test.py --disable_warnings
python3.12 phn_output.py example.svg > converted.phn
```

Python 3.12で動作を確認しています。テストが失敗すると終了コードは1になります。
変換結果は [example.phn](codes/example.phn) と比較できます。初期設定では元のSVGデータもコメントとして出力されます。

## 配布ファイルと案内ページの更新

- [codes/](codes/) で `python3.12 zip_this_project.py` を実行すると、変換本体の `__version__` と日時を使った名前でZIPが作られます。作例を更新した場合は、先に `example.phn` も作り直します。
- 公開するZIPは [zip/](zip/) に置きます。日本語版の `index.html` と `changes.html`、英語版の `index_en.html` と `changes_en.html` のリンクと版数を更新します。図形の対応表は `specification.html` と `specification_en.html` にあります。
- 公開版のヘッダーには、配信用のHTMLを生成した日付を日本時間で表示します。日付にマウスを合わせるかタップすると、時刻も確認できます。ローカル版は `LOCAL` と表示します。
- ルートの `make` は必要に応じて `npm ci` を実行し、`npm run lint` でHTMLを検証してJavaScriptとCSSを自動修正・整形します。続いて `npm test` で公開用スクリプトを検査し、Pythonで変換テストを実行します。Pythonのコマンドは `make PYTHON=python3.12` のように指定できます。
- `npm run lint:check` はファイルを書き換えずに検査します。GitHub Pagesでは、この検査とJavaScript・Pythonのテストに合格したコミットだけを公開します。

## 作者欄のロゴ

[X](https://about.x.com/ja/who-we-are/brand-toolkit)、[Bluesky](https://bsky.social/about/support/icons)、[GitHub](https://brand.github.com/foundations/logo) のロゴの権利は各社に帰属します。
