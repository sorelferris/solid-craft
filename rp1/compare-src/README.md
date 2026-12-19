# 人形机器人关节与动作对比

[在线对比](https://sorelferris.github.io/solid-craft/compare/) · [RP1 和 G1 髋关节](https://sorelferris.github.io/solid-craft/compare/?a=rp1&b=g1&mode=joint&area=hip) · [Open Sprite 和 T2 前屈](https://sorelferris.github.io/solid-craft/compare/?a=sprite&b=t2&move=4&t=800) · [G1+ 和 Lite Pro 肩部](https://sorelferris.github.io/solid-craft/compare/?a=g1plus&b=lite&mode=joint&area=shoulder)

## 操作

- 两边各选一款模型，拖动旋转，右键或 Shift 拖动平移，滚轮和双指缩放。视窗聚焦后支持方向键和加减键。同步按钮可以解除双机联动，尺子按钮切换到相同的毫米比例尺。
- 点击连杆进入关节结构视图，也可从右侧选择位置。支持先调整一个关节，再换部位叠加动作。切换自然姿态或机械零位会重置调整。面板里的滑块是相对角度，读数表是各自原始关节角。
- 在动作页观察手脚轨迹。切到运动空间页可显示实际尺寸下的共同采样格。右上角可复制包含机型、动作进度或关节调整的链接。

## 模型与来源

按固定版本计算。自由度排除浮动基座、外接手指和固定关节。浏览器端使用原运动链、原轴向和独立限位，按部位做动作映射。几何采用经减面、法线重建、量化并重新配色的可视网格，不提供内部零件测绘精度。改编于 2026-12-20。

| 来源 | 轴数 | 特殊处理 |
|---|---:|---|
| [RoboParty RP1](https://github.com/Roboparty/RP1_description/blob/93cf6cd84316be6446e8f04e9013b4c0f6c40e45/mjcf/robot_24dof.xml) | 24 | 使用[现有源码包](../RP1-Explorer-source.zip)中的连杆和网格。按双连杆几何近似显示踝部，交叉组合限位未做可行性判定。来源声明见包内 notices 目录。 |
| [Unitree G1 mode 15](https://github.com/unitreerobotics/unitree_ros/blob/37e8cf528f1e2bded0cd615b63b7b66b6881b3cc/robots/g1_description/g1_29dof_mode_15.urdf) | 29 | 固定头、三轴腰。 [BSD-3-Clause](../compare/models/g1.txt) |
| [Unitree G1+](https://github.com/unitreerobotics/unitree_ros/blob/37e8cf528f1e2bded0cd615b63b7b66b6881b3cc/robots/g1_description/g1_pl.urdf) | 31 | 双轴颈部，保留各网格原始缩放。 [BSD-3-Clause](../compare/models/g1plus.txt) |
| [Booster T2](https://github.com/BoosterRobotics/booster_assets/blob/12a97516f57469078707afb587a5f84c1cb110d1/robots/T2/T2_31dof/T2_31dof.urdf) | 31 | 根为胸腔，反算骨盆坐标。elbow_pitch 为上臂轴向旋转，elbow_yaw 对应屈肘。 [BSD-3-Clause](../compare/models/t2.txt) |
| [Open Sprite v5 run002](https://github.com/TonyInvent/open_sprite/blob/f474b2660a6a445e8487340025ac05f4f8caf3f1/models/sprite0825_v5_supermimic_run002_20261106/sprite0825_float.urdf) | 31 | 保留倾斜髋轴，跳过透明足底接触代理。派生网格按 [AGPL-3.0](../compare/models/sprite.txt) 提供。[输入网格与 URDF](https://github.com/TonyInvent/open_sprite/tree/f474b2660a6a445e8487340025ac05f4f8caf3f1/models/sprite0825_v5_supermimic_run002_20261106)及本目录转换源码公开。 |
| [Berkeley Humanoid Lite V2 Pro](https://github.com/berkeley-humanoids/lite_description/blob/adfa06d0a9eedae8fef732f78dcd4a36b15d8f21/lite_description/robots/lite_pro/urdf/lite_pro.urdf) | 34 | 固定骨盆模型。按实际轴位置将 ankle_yaw 列于膝部附近的小腿旋转。 [MIT](../compare/models/lite.txt) |

第三方前端库的许可见 [libraries.txt](../compare/libraries.txt)。程序不连接硬件。自然姿态是本页选用的垂臂参考，原始角度基准和方向在 [motion.js](motion.js) 中定义。局部关节倾斜时，相同控制增量可能得到不同的末端位移。抬手、下蹲等是正向运动学插值，未做动力学、平衡、碰撞或载荷验证。

## 计算口径

- 轴间距用世界坐标下两条转轴的公垂线长度计算。参数表使用左侧机械零位，结构视图随姿态实时计算。0 mm 只表示这两条轴线相交。共点参考在俯仰轴原点放置理想正交三轴，不表示实测人体参数。
- 扇形画在转轴的法平面上，径向起点是示意参考，展示上下限和当前角度。三轴颜色对应当前部位的滑块次序。
- 腕心、踝心指近端腕轴、踝俯仰轴原点。点云是独立关节限位内 1,600 个 Halton 样本。重叠率按骨盆坐标下边长 80 mm 的占用格交并比估计，受网格大小、采样数和连杆尺度影响。
- 手腕、头、脚的转动轨迹用局部方向参考点表示。下蹲对齐双踝中点，显示髋部轨迹。其余示范动作固定骨盆。
- 仅比较公开的运动链。RP1 原有结构浏览器单独提供可用的制造件和电机图。参数页只链接已有的 RP1 成本研究，其他机型缺少同口径的采购数据。

## 构建和测试

仓库自带 [静态站点](../compare/)。从仓库根目录执行以下命令后打开 http://127.0.0.1:8000/compare/ 。模型按需加载，使用 HTTP 服务。

    python3 -m http.server 8000 --bind 127.0.0.1 --directory rp1

修改界面或运动映射后，在本目录下执行以下命令。Node.js 22 及以上可用。

    npm ci
    npm test
    npm run build

如需重建几何，在本目录使用 Python 3.11 至 3.13 的独立环境执行以下命令。脚本从固定提交下载文件，按 inputs.json 核验 SHA-256。缓存目录按机型分开，RP1 直接使用仓库中的源码包。

    python3 -m pip install -r requirements.txt
    python3 assets.py ~/.cache/solid-craft/humanoid-compare
    npm test

[assets.py](assets.py) 写入模型元数据和 zlib 压缩的顶点、法线、索引流。[scene.js](scene.js) 负责解码、视窗、标注和 RP1 踝部随动。测试覆盖六款机型的网格索引、转轴数、髋肩几何、左右运动方向、限位、零位和运动空间。GitHub Pages 仅在 gh-pages 分支发布静态文件。
