# Otto — Foundry エージェント テンプレート

Microsoft Foundry のエージェント **Otto**(Executive Assistant Agent)を、
機密・環境依存の値を分離した再デプロイ可能なテンプレートとして管理します。

## 構成

| パス | 説明 |
| --- | --- |
| `agents/Otto/agent.template.yaml` | `${VAR}` プレースホルダー入りのエージェント定義（コミット対象） |
| `agents/Otto/agent.yaml` | レンダリング後の実ファイル（**Git 管理外**・実値を含む） |
| `scripts/render.py` | テンプレートへ環境変数を注入して `agent.yaml` を生成 |
| `scripts/deploy.py` | `agent.yaml` から新しいエージェントバージョンを Foundry へデプロイ |
| `scripts/sanitize.py` | 実値を持つ manifest を汎用化し、GitHub Secrets へ同期 |
| `scripts/check_secrets.py` | ステージ済み差分に実値が混入していないか検査 |
| `.githooks/pre-commit` | コミット時に汎用化・秘匿化・Secrets 同期・漏洩検査を実行 |
| `.env.example` | 必要な変数の一覧（`.env` にコピーして使用） |
| `.github/workflows/deploy.yml` | render → 承認ゲート → Foundry へデプロイ |

## 秘匿化・汎用化した値

以下は GitHub Secrets（および `.env`）で管理し、テンプレートには含めません。

- `AZURE_SUBSCRIPTION_ID` / `AZURE_RESOURCE_GROUP` / `AZURE_AI_ACCOUNT` / `AZURE_AI_PROJECT`
- `INSTANCE_IDENTITY_PRINCIPAL_ID` / `INSTANCE_IDENTITY_CLIENT_ID`
- `BLUEPRINT_PRINCIPAL_ID` / `BLUEPRINT_CLIENT_ID` / `BLUEPRINT_ID`
- `AGENT_GUID`

## ローカルでのレンダリング

```powershell
Copy-Item .env.example .env   # 実値を設定
# .env を読み込んで環境変数へ展開
Get-Content .env | Where-Object { $_ -and $_ -notmatch '^\s*#' } | ForEach-Object {
    $k,$v = $_ -split '=',2; [Environment]::SetEnvironmentVariable($k.Trim(), $v.Trim())
}
python scripts/render.py
```

## CI

`main` への push または手動実行で、Secrets から `agent.yaml` を生成・検証し、
`production` 環境の**レビュー承認**を経て Foundry に新しいエージェントバージョンを
デプロイします。

## コミット時の自動化（pre-commit フック）

クローンごとに一度だけ有効化します。

```powershell
git config core.hooksPath .githooks
```

有効化後、`git commit` のたびに次が自動実行されます（[.githooks/pre-commit](.githooks/pre-commit)）。

1. ローカルの `agents/Otto/agent.yaml`（実値）を `.env` を使って汎用化し、
   `agent.template.yaml` を再生成（秘匿化）。
2. `.env` の値を GitHub Secrets へ同期（`gh secret set`）。
3. テンプレートを `git add`。
4. ステージ済み差分に実値が残っていないか検査し、混入時はコミットを中断。

これにより「汎用化 → 秘匿化 → Secrets 追加 → コミット」がコミット操作だけで完結します。

## デプロイ／レビューの流れ

```mermaid
flowchart LR
    A[agent.yaml 編集] --> B[git commit]
    B -->|pre-commit| C[汎用化+Secrets同期+検査]
    C --> D[PR 作成]
    D -->|レビュー承認| E[main へマージ]
    E --> F[GitHub Actions: render]
    F --> G{production 承認}
    G -->|承認| H[Foundry へ create_version]
```

## デプロイに必要な追加 Secrets

`scripts/deploy.py` と OIDC ログインのため、以下も GitHub Secrets に登録します。

- `FOUNDRY_PROJECT_ENDPOINT` — Foundry プロジェクトのエンドポイント
- `AZURE_CLIENT_ID` / `AZURE_TENANT_ID` — OIDC 用アプリ登録（フェデレーション資格情報）

対象のアプリ登録には、Foundry プロジェクトへの適切なロール
（例: Azure AI User / Azure AI Project Manager）が必要です。
