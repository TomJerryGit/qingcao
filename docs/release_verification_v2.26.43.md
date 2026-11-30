# 发布资产验证（v2.26.43）

日期：2026-11-30

## 结果

| 检查 | 结果 |
|---|---|
| Release 资产数量 | 4 |
| SHA256 下载校验 | **PASS**（`release_verify.py --download-sha`） |
| ZIP Ed25519 签名 | **PASS**（trusted key `1f32f745`） |
| 自动验签 | Release 工作流已改为 `--verify-sig` |

## 命令

```powershell
python tools/release_verify.py --tag v2.26.43 --download-sha
```

```powershell
$env:QINGCAO_PLUGIN_PUBKEY = "<resources/trusted_keys.json 中的 public_key>"
python tools/key_rotation.py `
  --verify QingCaoEditor-v2.26.43-windows.zip `
  --sig QingCaoEditor-v2.26.43-windows.zip.sig
```

## 说明

- 发布签名为裸 base64 Ed25519，验签需显式提供公钥；
- 信任公钥来自 `resources/trusted_keys.json`，key_id `1f32f745`；
- 下载的临时 ZIP/SIG 已在验证后清理。
