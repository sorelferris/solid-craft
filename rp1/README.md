# RP1 设计与复刻研究

**[在线对比六款人形机器人](https://sorelferris.github.io/solid-craft/compare/)** · [实现与数据来源](compare-src/) · [在线研究首页](https://sorelferris.github.io/solid-craft/)

对比页包含 RP1、G1、G1+、Booster T2、Open Sprite 和 Berkeley Humanoid Lite V2 Pro。可以同步操作、观察关节转轴和限位、比较末端采样空间。对比页需通过 HTTP 打开。

打开 [研究首页](index.html) 可在本地浏览三维模型、成本评估、电机方案和仿真结果。

| 主题 | 报告与数据 |
|---|---|
| 复刻成本 | [评估报告](cost/RP1-review.md) · [国内采购和加工预算](cost/RP1-CN-20261215.xlsx) |
| 电机替换 | [方案对比](motors/RP1-motors.html) · [负载数据](motors/RP1-loads.csv) · [离线筛查包](motors/RP1-offline.zip) |
| 仿真 | [交互回放](simulation/RP1-simulation.html) · [视频](simulation/RP1-replay.mp4) · [复现实验包](simulation/RP1-sim-kit.zip) |

## RoboParty RP1 三维结构浏览器

下载 [RP1-Explorer.html](RP1-Explorer.html)，用支持 WebGL 2 的浏览器打开即可离线查看。GitHub 页面只提供文件下载。打开模型后，拖动旋转，滚轮缩放，双击聚焦。

![RP1 整机和关节目录](RP1-preview.png)

- **整机装配**支持调节 24 个关节、回放仿真步态和拆看胸腔及并联脚踝。
- **关节模组**支持对 RMM10062、RMM8463、RMM6562 做轴向分解和剖切。
- **制造零件**收录 126 款制造件，可按料号搜索，查看材料、尺寸和原始 STEP 链接。

[整机 GLB](RP1-24.glb) 采用机械零位，单位为米，Y 轴向上。[网页源码包](RP1-Explorer-source.zip) 包含几何缓存、构建脚本、数据来源和许可声明。解压后在 `rp1-explorer` 目录依次运行 `npm ci` 和 `npm run build`，生成 `web/RP1-Explorer.html`。

模型依据 RoboParty 的 [整机描述](https://github.com/Roboparty/RP1_description/tree/93cf6cd84316be6446e8f04e9013b4c0f6c40e45)、[机械图纸](https://github.com/Roboparty/RP1_hardware/tree/936f8093f4adda0b36ef148b354b6b2378538a1e/01_Mechanic) 和 [ROMOMO 模组](https://github.com/Roboparty/ROMOMO/tree/ecbaf0d5a4c2eaa4c58d290a4d02d44501186129/modules) 制作。部分胸腔支架位置按孔位和接触面推定，电气与线束未全部建模。加工尺寸请核对原图。
