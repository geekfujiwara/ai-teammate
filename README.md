# ai-teammate — kobito Foundry エージェント

Microsoft Foundry の **kobito** エージェントを SDK ベースで CI/CD デプロイし、
Teams / Microsoft 365 Copilot に公開するためのリポジトリです。

秘匿値（サブスクリプション ID・各種 GUID・エンドポイント）は **GitHub Secrets と
ローカル `.env` にのみ**保持し、コミットするのは汎用化済みテンプレートだけです。

## 構成

| パス | 説明 |
| --- | --- |
| `agents/kobito/agent.template.yaml` | `${VAR}` プレースホルダー入りのエージェント定義（コミット対象） |
| `agents/kobito/agent.yaml` | レンダリング後の実ファイル（**Git 管理外**・実値を含む） |
| `teams/manifest.template.json` | Teams アプリ manifest のテンプレート（`${VAR}` 入り・コミット対象） |
| `kobito.png` | エージェントアイコンの元画像 |
| `scripts/render.py` | テンプレートへ環境変数を注入して `agent.yaml` を生成 |
| `scripts/deploy.py` | `agent.yaml` から新しいエージェントバージョンを Foundry へデプロイ |
| `scripts/create_blueprint.py` | 共有可能な Agent Blueprint（マネージド ID）を作成・一覧表示 |
| `scripts/create_instance.py` | Agent Template からエージェントインスタンスを作成 |
| `scripts/build_teams_package.py` | manifest をレンダリングし `kobito.png` からアイコンを生成して ZIP 化 |
| `scripts/sanitize.py` | 実値を持つ manifest を汎用化し、GitHub Secrets へ同期 |
| `scripts/check_secrets.py` | ステージ済み差分に実値が混入していないか検査 |
| `scripts/review_sanitization.py` | 決定論的なレビューゲート（秘匿化・汎用化を検査し Pass/Fail） |
| `.githooks/pre-commit` | コミット時に汎用化・秘匿化・Secrets 同期・漏洩検査を実行 |
| `.env.example` | 必要な変数の一覧（`.env` にコピーして使用） |
| `.github/copilot-instructions.md` | レビュー担当 Copilot エージェントのカスタム指示 |
| `.github/workflows/review.yml` | PR で `sanitization-review` を必須チェックとして実行 |
| `.github/workflows/deploy.yml` | render → 承認 → Foundry へデプロイ（新版は Teams/M365 に自動配信） |

## 秘匿化・汎用化する値

| 変数 | 秘匿 | 用途 |
| --- | --- | --- |
| `AZURE_SUBSCRIPTION_ID` / `AZURE_RESOURCE_GROUP` / `AZURE_AI_ACCOUNT` / `AZURE_AI_PROJECT` | ○ | ARM パス構築 |
| `FOUNDRY_PROJECT_ENDPOINT` | ○ | Foundry プロジェクトのエンドポイント |
| `INSTANCE_IDENTITY_PRINCIPAL_ID` / `INSTANCE_IDENTITY_CLIENT_ID` | ○ | エージェントのマネージド ID |
| `BLUEPRINT_PRINCIPAL_ID` / `BLUEPRINT_CLIENT_ID` / `AGENT_GUID` | ○ | blueprint とエージェントの識別子 |
| `BOT_IDENTITY_CLIENT_ID` / `BOT_NAME` | ○ | Teams 公開（botId / Bot Service 名） |
| `A365_AGENT_BLUEPRINT_ID` | ○ | Agent 365 の Agent Identity Blueprint（GUID）。設定するとインストールごとに専用の Entra Agent ID を持つインスタンスが作られる |
| `AGENT_NAME` / `BLUEPRINT_ID` | — | 公開識別子（`kobito`）。秘匿対象外 |

> **注意:** Foundry の `BLUEPRINT_ID`（マネージド ID の設計図）と
> `A365_AGENT_BLUEPRINT_ID`（Agent 365 のインスタンス化用）は**別物**です。
> 後者は `a365 setup blueprint -n kobito` で作成し、未設定の場合
> `scripts/build_teams_package.py` は共有エージェント用パッケージを生成します。

## ローカルでのレンダリング

```powershell
Copy-Item .env.example .env   # 実値を設定
Get-Content .env | Where-Object { $_ -and $_ -notmatch '^\s*#' } | ForEach-Object {
    $k, $v = $_ -split '=', 2
    [Environment]::SetEnvironmentVariable($k.Trim(), $v.Trim(), 'Process')
}
python scripts/render.py
```

## コミット時の自動処理

`.githooks/pre-commit`（`git config core.hooksPath .githooks` で有効化）が
次を自動実行します。

1. `agents/kobito/agent.yaml` を汎用化して `agent.template.yaml` を再生成
2. 実値を GitHub Secrets へ同期
3. テンプレートをステージ
4. ステージ済み差分に実値が残っていないか検査（残っていればコミットを中止）

## レビュープロセス（GitHub Copilot レビューエージェント）

- **カスタム指示**: [.github/copilot-instructions.md](.github/copilot-instructions.md) が
  秘匿化・汎用化の観点でレビューする役割を定義します。PR で Copilot コードレビューが
  この指示に従って自動レビューします。
- **決定論チェック `sanitization-review`**:
  [scripts/review_sanitization.py](scripts/review_sanitization.py) が秘匿化・汎用化を
  機械的に検査し、実値混入やテンプレート未汎用化があれば Fail。必須ステータス
  チェックとして merge をブロックします。

```mermaid
flowchart TD
    A[ローカル編集] --> B[git commit]
    B -->|pre-commit| C[汎用化+Secrets同期+検査]
    C --> D[PR 作成]
    D --> E[Copilot レビュー + sanitization-review]
    E -->|Pass| F[main へマージ]
    F --> G[deploy.yml: 多段の自律ゲート → create_version]
    G --> H[常に最新を使用 → Teams/M365 に自動配信]
```

## デプロイ前の多段レビュー（カスタムプロンプト エージェント）

[.github/workflows/deploy.yml](.github/workflows/deploy.yml) は、デプロイの前に
4 つのレビューエージェントとリリース判定エージェントを **ジョブ単位** で直列実行します。
各エージェントは [.github/prompts/](.github/prompts) のカスタムプロンプトだけで定義され、
判定根拠は [scripts/gate_rules.py](scripts/gate_rules.py) のルールに固定されています
（HITL 承認なし・ルールベースで自律判定）。ジョブが分かれているため、Actions の
実行履歴では各ゲートが 1 枚のカードとして見えます。

| # | ジョブ | エージェント | ルール |
| --- | --- | --- | --- |
| 1 | 品質チェック | `quality-inspector` | `Q1`-`Q5` YAML 妥当性・テンプレート整合・依存バージョン |
| 2 | 汎用性チェック | `generalization-auditor` | `G1`-`G4` 実値の非混入・GitHub Secrets 経由の注入 |
| 3 | セキュリティレビュー | `security-reviewer` | `S1`-`S6` 最小権限・サプライチェーン・インジェクション |
| 4 | 可読性チェック | `readability-editor` | `R1`-`R5` 命名・コメント・行長 |
| 5 | リリース判定 | `release-gatekeeper` | `A1` 4 ゲートすべて PASS で GO |

共通の実行ロジックは再利用可能ワークフロー
[.github/workflows/agent-gate.yml](.github/workflows/agent-gate.yml) にあります。
`COPILOT_CLI_TOKEN` シークレットを設定すると、各ゲートで Copilot CLI が
担当プロンプトを実行し、判定結果に修正手順を追記します（未設定ならルールのみで判定）。
ローカルでも同じ判定を再現できます。

```powershell
py scripts/gate_rules.py --gate quality --out .gate/quality.json
py scripts/gate_rules.py --gate generalization --out .gate/generalization.json
py scripts/gate_rules.py --gate security --out .gate/security.json
py scripts/gate_rules.py --gate readability --out .gate/readability.json
py scripts/gate_rules.py --gate release --verdict-dir .gate
```

```mermaid
flowchart LR
    Q[1. quality-inspector] --> G[2. generalization-auditor]
    G --> S[3. security-reviewer]
    S --> R[4. readability-editor]
    R --> A[5. release-gatekeeper]
    A --> P[6. レビュー結果まとめ]
    A -->|PASS| M[7. マニフェスト生成]
    M --> D[8. Foundry へデプロイ]
    D --> N[9. リリースの記録]
    P --> N
    A -->|FAIL| X[デプロイ中止]
```

## レビュー結果の一覧表示

エージェントごとに個別に見なくてもよいように、結果は 2 か所へ集約されます。

| 見たいもの | 画面 | 生成元 |
| --- | --- | --- |
| その実行のレビュー結果を 1 発で | Actions 実行ページの **Job Summary**（`6. レビュー結果まとめ`） | [scripts/review_report.py](scripts/review_report.py) |
| 過去のデプロイを時系列で一覧 | **Releases**（タグ `agent-v<版数>` ごとに 1 件） | `9. リリースの記録` ジョブ |

- 集約レポートには **GO / NO-GO**、ゲート別の判定表、失敗ルール ID、全指摘（折りたたみ）、
  コミット・実行リンク・デプロイ結果が 1 枚に収まります。
- リリースは Foundry のエージェント版数と 1:1 で対応し、リリースノートに同じ集約レポートが入ります。
- `6.` は `if: always()` なので、ゲートが FAIL してデプロイが中止された実行でも
  「いつ・何が理由で止まったか」を Job Summary で追えます（リリースはデプロイ成功時のみ）。
- 集約レポートは `review-report` アーティファクト（保持 90 日）としても残ります。

## Agent Blueprint の作成

Blueprint（エージェントのマネージド ID）は
[scripts/create_blueprint.py](scripts/create_blueprint.py) で作成します。

```powershell
python scripts/create_blueprint.py --name kobito   # lifecycle=Manual で作成
python scripts/create_blueprint.py --list           # 一覧
python scripts/create_blueprint.py --name kobito --show
```

- 本スクリプトが作る blueprint は **`lifecycle=Manual`** なので、複数のエージェントから共有できます。
- エージェントが暗黙的に作る blueprint は `lifecycle=Auto` で、そのエージェント専用のため他から参照できません。
- Blueprint は `azure-ai-projects` の操作グループに未公開のため、認証済みクライアントの
  `send_request` で `/managedAgentIdentityBlueprints` を呼び出します（SDK ベース、ポータル操作なし）。

## Agent Template からインスタンスを作成

```powershell
# 公開済み manifest（テンプレート）ID とパラメーターから作成
python scripts/create_instance.py --name kobito-sales --template-id <manifest-id> --parameter region=japaneast

# blueprint を参照して作成
python scripts/create_instance.py --name kobito-sales --mode blueprint --blueprint-id kobito

# テンプレート定義を複製して独立したエージェントを作成
python scripts/create_instance.py --name kobito-sales --mode definition
```

| モード | SDK API | 用途 |
| --- | --- | --- |
| `manifest` | `agents.create_version_from_manifest` | 公開済みテンプレート ID + パラメーター値で作成 |
| `definition` | `agents.create_version` | テンプレート定義を複製 |
| `blueprint` | `agents.create_version(blueprint_reference=...)` | blueprint を共有（`lifecycle=Manual` が必要） |

## Teams への公開

```powershell
# 1. blueprint（共有可能・lifecycle=Manual）
python scripts/create_blueprint.py --name kobito

# 2. blueprint を参照するエージェント
python scripts/create_instance.py --name kobito --mode blueprint --blueprint-id kobito

# 3. Azure Bot Service（msaAppId = エージェントの instance identity client id）
az bot create --resource-group $env:AZURE_RESOURCE_GROUP --name $env:BOT_NAME `
  --app-type SingleTenant --appid $env:BOT_IDENTITY_CLIENT_ID --tenant-id $env:AZURE_TENANT_ID `
  --endpoint "$env:FOUNDRY_PROJECT_ENDPOINT/agents/kobito/endpoint/protocols/activityprotocol?api-version=2025-11-15-preview" `
  --sku S1

# 4. Teams チャネルを有効化
az bot msteams create --resource-group $env:AZURE_RESOURCE_GROUP --name $env:BOT_NAME

# 5. Teams アプリパッケージ（アイコンは kobito.png）
python scripts/build_teams_package.py
```

```mermaid
flowchart LR
    A[kobito blueprint<br/>lifecycle=Manual] --> B[kobito エージェント]
    B --> C[Azure Bot Service<br/>msaAppId = instance identity]
    C --> D[MSTeams チャネル]
    D --> E[Teams アプリ manifest<br/>botId = msaAppId]
    E --> F[Teams 管理センターへアップロード]
```

- `color.png`（192x192）と `outline.png`（32x32・白シルエット）を `kobito.png` から自動生成
- 出力 `teams/kobito-teams-app.zip` は実値を含むため **Git 管理外**
- Teams 管理センター > アプリを管理 > アップロード で登録し、組織向けのアクセス許可を設定

Teams で **kobito** をクリックすると、利用者ごとに専用のエージェントセッション
（インスタンス）が開始されます。blueprint が `lifecycle=Manual` のため、同じ
blueprint を参照する別のエージェントを追加で作成することもできます。

## デプロイに必要な追加 Secrets

`scripts/deploy.py` と OIDC ログインのため、以下も GitHub Secrets に登録します。

- `FOUNDRY_PROJECT_ENDPOINT` — Foundry プロジェクトのエンドポイント
- `AZURE_CLIENT_ID` / `AZURE_TENANT_ID` — OIDC 用アプリ登録（フェデレーション資格情報）

対象のアプリ登録には、Foundry プロジェクトへの適切なロール
（例: Azure AI Developer / Cognitive Services User）が必要です。
