# DailyNEWS(朝のニュース)

毎朝、政治・経済・株価指数・地政学・半導体/技術の重要ニュースと、コンサルタント向けスキル・AI開発スキル・ニュースの用語解説を届けるPWAです。

- `index.html` … アプリ本体(「ニュース」「スキル」「株価」の3タブ。「スキル」は「コンサル」「AI開発」「用語集」に分かれます)。データは `news.json` を読み込みます
- `news.json` … 毎朝の自動更新で書き換わるデータ(ニュース・指数・今日のポイント・スキル履歴)
- `tools/update_data.py` … 毎朝の更新で `news.json` を作るスクリプト。銘柄一覧と過去のスキルを保ったまま、今日の値だけを入れます。株価チャート用の終値の履歴(`quotes.hist`、最大260営業日)にも1日分を足します
- `tools/ai_skill_roadmap.md` … AI開発スキルで扱うテーマの順番。毎朝の更新が上から1つずつ選びます
- `manifest.json` / `sw.js` / `icons/` … ホーム画面に追加するための設定
- `widget/scriptable-widget.js` … iPhoneウィジェット(Scriptableアプリ用)

## 使い方
1. GitHub Pagesを有効にする(Settings → Pages → Branch: `main` / `/ (root)`)
2. 公開URLをSafariで開き、共有 → ホーム画面に追加
3. ウィジェット: Scriptableを入れ、`widget/scriptable-widget.js` を貼り付け。ParameterにID(`semis`, `markets`, `skill` など)を入れると表示を切り替えられます
