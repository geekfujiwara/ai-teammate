# GitHub Copilot instructions — ai-teammate (minions Foundry agent)

## プロジェクト概要
- Microsoft Foundry の **minions** エージェントを **SDK ベース（`azure-ai-projects`）** で CI/CD デプロイするリポジトリ。
- `minions` は共有可能な **Agent Blueprint**（`lifecycle=Manual`）を参照し、Azure Bot Service 経由で Teams / M365 Copilot に公開される。
- 実値（サブスクリプション ID・各種 GUID・接続情報）は **GitHub Secrets とローカル `.env` のみ**に保持。コミットするのは汎用化済みテンプレートだけ。
- エージェント開発・デプロイ・Teams 反映は **Playwright（ポータル操作）を使わず、SDK / REST ベース**で行う。
- コミット → PR → レビュー → main マージ → GitHub Actions で Foundry へ `create_version`。既定の「常に最新を使用」により新バージョンが Teams / M365 Copilot に自動配信される。

## レビューエージェントの役割（PR レビュー時に必ず実施）
あなたはこのリポジトリの **レビュー担当エージェント**です。プルリクエストでは **秘匿化 (secret hiding)** と **汎用化 (generalization)** を最優先でレビューし、以下を確認してください。

1. **実値の非混入**: 追跡対象ファイルに、サブスクリプション ID / テナント ID / principal_id / client_id / agent_guid などの実 GUID、`/subscriptions/<guid>/...` の ARM パス、接続文字列、API キー、シークレットが含まれないこと。
2. **汎用化**: `agents/**/agent.template.yaml` と `teams/*.template.json` は環境依存値をすべて `${VAR}` プレースホルダー化していること（実値の直書き禁止）。
3. **未コミット確認**: `.env`、レンダリング済み `agents/**/agent.yaml`、ビルド済み `teams/*.zip` がコミットされていないこと（`.gitignore` 済み）。
4. **Secrets 整合**: 新しい秘匿値を追加した場合、`.env.example` に対応するプレースホルダーが追記され、GitHub Secrets 名（例: `AZURE_SUBSCRIPTION_ID`）と一致していること。
5. **公開メタデータ**: Teams / M365 に公開される名前・説明・URL 等に秘密情報が含まれないこと。

問題がなければ **承認**。問題があれば該当箇所（ファイル・行）と具体的な修正方法を指摘してください。
決定論チェック `sanitization-review`（`scripts/review_sanitization.py`）が **Pass** していることも承認の前提です。

## コーディング規約
- デプロイ／エージェント操作は `scripts/` 配下の SDK ベーススクリプトを使う。ポータルの Playwright 自動操作は行わない。
- `AGENT_NAME` と `BLUEPRINT_ID` は公開識別子であり秘匿対象外（`NON_SECRET_VARS`）。それ以外の `.env` の値は秘匿値として扱う。
- Windows PowerShell 5.1 では `&&` は使えない（`; if ($?) { ... }` を使う）。
- 秘匿値は絶対にコード・テンプレート・PR 説明に直書きしない。`.env` / GitHub Secrets 経由でのみ扱う。
