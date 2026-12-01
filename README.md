> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 办公耗材试用位收益决策

批发电商投放员用它处理企业耗材试用曝光机会，取得按净增收益签发的试用放量指令。复盘分位置曝光和延迟首单，构建贝叶斯平滑概率，按样本支持度和边际收益控制试用位。

## 启动与演示

```bash
docker compose up -d --build --wait
docker compose exec -T app python -m trial_offer.cli price-trial-slot --summary
docker compose exec -T app python -m trial_offer.cli price-trial-slot --case exception --summary
docker compose exec -T app python -m trial_offer.cli inspect placement_ledger
docker compose exec -T app pytest -q
```

- 接口文档 `http://127.0.0.1:18264/docs`


调用 `/api/scenarios/regular` 或 `/api/scenarios/exception` 取业务单据，将其中的 `values` 原样 POST 到 `/api/run`。单独执行阶段时，可在接口文档里查看阶段契约。

CLI 的 `--input` 支持 JSON 文件与标准输入 `-`。`--stop-at` 可以在任一阶段停算。可将完整输出保存到文件，再执行 `verify <决策单路径> --input <原单据路径>` 核对。

[业务规格](docs/SPEC.md)
