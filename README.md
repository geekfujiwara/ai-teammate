# Otto — Foundry エージェント テンプレート

Microsoft Foundry のエージェント **Otto**(Executive Assistant Agent)を、
機密・環境依存の値を分離した再デプロイ可能なテンプレートとして管理します。

## 構成

| パス | 説明 |
| --- | --- |
| `agents/Otto/agent.template.yaml` | `${VAR}` プレースホルダー入りのエージェント定義（コミット対象） |
| `agents/Otto/agent.yaml` | レンダリング後の実ファイル（**Git 管理外**・実値を含む） |
| `scripts/render.py` | テンプレートへ環境変数を注入して `agent.yaml` を生成 |
| `.env.example` | 必要な変数の一覧（`.env` にコピーして使用） |
| `.github/workflows/deploy.yml` | Secrets から実値を注入してレンダリング／検証 |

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
アーティファクトとして出力します。実デプロイの有効化手順は
`.github/workflows/deploy.yml` 末尾のコメントを参照してください。
