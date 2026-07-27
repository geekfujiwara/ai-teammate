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
| `scripts/create_instance.py` | Agent Template からエージェントインスタンスを作成（SDK） |
| `scripts/create_blueprint.py` | 共有可能な Agent Blueprint（マネージド ID）を作成・一覧表示 |
| `scripts/sanitize.py` | 実値を持つ manifest を汎用化し、GitHub Secrets へ同期 |
| `scripts/check_secrets.py` | ステージ済み差分に実値が混入していないか検査 |
| `scripts/review_sanitization.py` | 決定論的なレビューゲート（秘匿化・汎用化を検査し Pass/Fail） |
| `teams/manifest.template.json` | Teams アプリ manifest のテンプレート（`${VAR}` 入り・コミット対象） |
| `scripts/build_teams_package.py` | manifest をレンダリングし `otto.png` からアイコンを生成して ZIP 化 |
| `.githooks/pre-commit` | コミット時に汎用化・秘匿化・Secrets 同期・漏洩検査を実行 |
| `.env.example` | 必要な変数の一覧（`.env` にコピーして使用） |
| `.github/copilot-instructions.md` | レビュー担当 Copilot エージェントのカスタム指示 |
| `.github/workflows/review.yml` | PR で `sanitization-review` を必須チェックとして実行 |
| `.github/workflows/deploy.yml` | render → 承認 → Foundry へデプロイ（新版は Teams/M365 に自動配信） |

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

## レビュープロセス（GitHub Copilot レビューエージェント）

PR では次の 2 段でレビューします。

- **決定論チェック `sanitization-review`**: [scripts/review_sanitization.py](scripts/review_sanitization.py) が秘匿化・汎用化を機械的に検査し、実値混入やテンプレート未汎用化があれば Fail。必須ステータスチェックとして merge をブロックします。
- **Copilot レビューエージェント**: [.github/copilot-instructions.md](.github/copilot-instructions.md) のルーブリックに従い、GitHub Copilot が PR で秘匿化・汎用化を定性レビュー。問題なければ承認します。

両方が問題なければレビュー Pass → main へマージ。

## デプロイ／レビューの流れ

```mermaid
flowchart LR
    A[agent.yaml 編集] --> B[git commit]
    B -->|pre-commit| C[汎用化+Secrets同期+検査]
    C --> D[PR 作成]
    D --> E[sanitization-review + Copilot レビュー]
    E -->|Pass| F[main へマージ]
    F --> G[GitHub Actions: deploy.py で create_version（SDK）]
    G --> H[常に最新を使用 → Teams/M365 に自動配信]
```

エージェント開発・Teams 反映は **SDK ベース**（`azure-ai-projects`）で、コミット →
CI/CD により適用されます。ポータルの Playwright 操作は使いません。Otto は Teams &
Microsoft 365 Copilot に発行済みで、既定の「常に最新を使用」により
`deploy.py` が作成した新バージョンが自動的に配信されます（Teams アプリ管理から
インスタンス作成可能）。エージェントアイコンには [otto.png](otto.png) を使用します。

## Agent Template からインスタンスを作成

[scripts/create_instance.py](scripts/create_instance.py) が Foundry SDK
（`azure-ai-projects`）でテンプレートからエージェントインスタンスを作成します。

```powershell
# 公開済み manifest（テンプレート）ID とパラメーターから作成
python scripts/create_instance.py --name otto-sales --template-id <manifest-id> --parameter region=japaneast

# テンプレート定義を複製して独立したエージェントを作成
python scripts/create_instance.py --name otto-sales --mode definition
```

| モード | SDK API | 用途 |
| --- | --- | --- |
| `manifest` | `agents.create_version_from_manifest` | 公開済みテンプレート ID + パラメーター値で作成 |
| `definition` | `agents.create_version` | テンプレート定義を複製（blueprint が `Lifecycle=Auto` の場合はこちら） |
| `blueprint` | `agents.create_version(blueprint_reference=...)` | blueprint を共有（`Lifecycle=Manual` が必要） |

ID は `.env` / 環境変数（`AGENT_TEMPLATE_ID`, `BLUEPRINT_ID`,
`FOUNDRY_PROJECT_ENDPOINT`）から解決され、コードには直書きしません。

## Agent Blueprint の作成

Blueprint（エージェントのマネージド ID）は
[scripts/create_blueprint.py](scripts/create_blueprint.py) で作成します。

```powershell
python scripts/create_blueprint.py --name minions   # lifecycle=Manual で作成
python scripts/create_blueprint.py --list           # 一覧
python scripts/create_blueprint.py --name minions --show
```

- 本スクリプトが作る blueprint は **`lifecycle=Manual`** なので、複数のエージェントから共有できます。
- エージェントが暗黙的に作る blueprint は `lifecycle=Auto` で、そのエージェント専用のため他から参照できません。
- Blueprint は `azure-ai-projects` の操作グループに未公開のため、認証済みクライアントの
  `send_request` で `/managedAgentIdentityBlueprints` を呼び出します（SDK ベース、ポータル操作なし）。

作成した blueprint はそのままインスタンス作成に使えます。

```powershell
python scripts/create_instance.py --name <agent> --mode blueprint --blueprint-id minions
```

## Teams アプリパッケージの作成（アイコン差し替え）

Teams 管理センターからインスタンスを作成する際のアプリパッケージは、
[teams/manifest.template.json](teams/manifest.template.json) と [otto.png](otto.png) から生成します。

```powershell
python scripts/build_teams_package.py
```

- `color.png`（192x192）と `outline.png`（32x32・白シルエット）を `otto.png` から自動生成
- `${INSTANCE_IDENTITY_PRINCIPAL_ID}` は `.env` / 環境変数から解決
- 出力 `teams/otto-teams-app.zip` は実値を含むため **Git 管理外**

生成した ZIP を Teams 管理センター > アプリを管理 > アップロード から登録し、
組織向けのアクセス許可を設定するとインスタンスを作成できます（一度きりの管理操作）。

## デプロイに必要な追加 Secrets

`scripts/deploy.py` と OIDC ログインのため、以下も GitHub Secrets に登録します。

- `FOUNDRY_PROJECT_ENDPOINT` — Foundry プロジェクトのエンドポイント
- `AZURE_CLIENT_ID` / `AZURE_TENANT_ID` — OIDC 用アプリ登録（フェデレーション資格情報）

対象のアプリ登録には、Foundry プロジェクトへの適切なロール
（例: Azure AI User / Azure AI Project Manager）が必要です。
