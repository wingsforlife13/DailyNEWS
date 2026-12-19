# DailyNEWS(朝のニュース)

毎朝、政治・経済・株価指数・地政学・半導体/技術の重要ニュースと、コンサルタント向けスキルトピックを届けるPWAです。

- `index.html` … アプリ本体(「ニュース」「スキル」の2タブ)。データは `news.json` を読み込みます
- `news.json` … 毎朝の自動更新で書き換わるデータ(ニュース・指数・今日のポイント・スキル履歴)
- `manifest.json` / `sw.js` / `icons/` … ホーム画面に追加するための設定
- `widget/scriptable-widget.js` … iPhoneウィジェット(Scriptableアプリ用)

## 使い方
1. GitHub Pagesを有効にする(Settings → Pages → Branch: `main` / `/ (root)`)
2. 公開URLをSafariで開き、共有 → ホーム画面に追加
3. ウィジェット: Scriptableを入れ、`widget/scriptable-widget.js` を貼り付け。ParameterにID(`semis`, `markets`, `skill` など)を入れると表示を切り替えられます
