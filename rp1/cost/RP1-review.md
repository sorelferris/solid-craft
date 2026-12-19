# RoboParty RP1 单台复刻评估

2026 年 12 月 15 日 · 中国大陆小批量采购与加工 · RP1.3.4 硬件快照 · 金额均为人民币

**建议先取得可启动的电控套件、配套电池和关节的书面供货条件，再决定整机立项。** 公开资料足以开始仿真、结构打样和子系统开发。已有机器人集成经验的团队拿到关键成套件后，有条件复刻 24 轴或 28 轴研究样机。只靠公开文件从裸板装到稳定行走，仍有厂商未公开的步骤。追求与交付 PRO 一致还要解决新版板卡、头部、双手和工装标定。

按本报告基准，24 轴首台准备 **11.86 万元**，28 轴 **12.91 万元**，加交互头、双手和 Orin NX 的近似 PRO **16.37 万元**。未取得 RP1 关节及原厂专用件的人民币成交单，也没有向工厂发图询价。确定性较高的是数量，最不确定的是关节价格、定制件能否拆售和联调工作量。

## 1　先确认要复刻哪一台

| 路线 | 本体与末端 | 可以依据的公开文件 | 首台用途 |
|---|---|---|---|
| 24 轴 | 双腿各 6、腰 2、双臂各 5，固定运控头，保护手 | [五轴臂整机表](https://github.com/Roboparty/RP1_hardware/blob/main/04_BOM/RP1.3.4%20（五自由度+运控头）BOM表.xlsx) 与 [24 轴推理](https://github.com/Roboparty/roboparty_inference/tree/49c7872c9dbb61de4b54799569d3e91d5022f4a4/robots/rp1_24dof) | 行走、强化学习和底层控制，最值得优先评估 |
| 28 轴 | 每臂增加两个腕关节，仍是固定头，含手部转接件，不含两只 RP Hand | [七轴臂整机表](https://github.com/Roboparty/RP1_hardware/blob/main/04_BOM/RP1.3.4%20（七自由度+运控头）BOM表.xlsx) 与 [28 轴推理](https://github.com/Roboparty/roboparty_inference/tree/49c7872c9dbb61de4b54799569d3e91d5022f4a4/robots/rp1) | 双臂遥操作、腕姿态与末端开发 |
| 30 轴 / 含手 42 自由度 | 28 + 交互头 2，双手再加 6 × 2 | [配置定义](https://github.com/Roboparty/RP1/blob/main/README.zh-CN.md)、[产品页](https://roboparty.com/products/RP1)与[内测活动](https://roboparty.com/activities/rp1seed) | 按升级增量计。未见与交付批次逐项一致的公开整表 |

**版本差异。** [厂商技术支持 FAQ](https://roboparty.com/contact#faq-heading)明确，和交付 PRO 相比，公开 BOM 约 85% 的零件料号与数量完全一致。板卡、线缆、终端电阻、盖板和紧固件存在变更，批次清单随购机提供。85% 描述物料一致性，不能用来估计开源完成率或复刻成功率。

**整机对照。** [11 月 25 日中国大陆种子内测](https://roboparty.com/activities/rp1seed)公布的含税价为 24 轴 99,000 元、PRO 139,000 元，页面同时列示 139,000、199,000 元的常规标价。活动限 100 席，需申请审核，未确认剩余名额。活动 PRO 含 Orin NX 16G 和两只 RP Hand，[常规产品页](https://roboparty.com/products/RP1)则将 Orin 列为选配。应按实际合同对齐配置。没有可直接对比的 28 轴活动价。

## 2　制约复刻的关键资料

| 环节 | 查到的内容 | 第一次做实物还需要什么 |
|---|---|---|
| 机械 | [SolidWorks 和 Parasolid 发布包](https://github.com/Roboparty/RP1_hardware/releases/tag/v0.1.1)、[STEP 与工艺清单](https://github.com/Roboparty/RP1_hardware/tree/main/01_Mechanic/02_Manufacturing) | 补充关键孔配合、形位公差、轴承与连杆压装、紧固与定位基准。主分支仅保留部分颜色、材料和表面处理说明（CMF），见[移除工程图的提交说明](https://github.com/Roboparty/RP1_hardware/commit/97941d340c122bbdf95ed95dfa75b31a76416e93)与[12 月更新](https://github.com/Roboparty/RP1_hardware/commit/936f8093f4adda0b36ef148b354b6b2378538a1e) |
| 关节 | [ROMOMO 规格、协议和测试](https://github.com/Roboparty/ROMOMO)、[驱动发行固件](https://github.com/Roboparty/roboparty_motors/tree/v2.3.0/firmware) | 关节内嵌固件源码未公开。预算按成品关节，需核固件版本、安装法兰、连接器、零位与售后 |
| 主控 | [板卡目录](https://github.com/Roboparty/RP1_hardware/tree/main/02_PCB)有 14 种设计的 Gerber 和贴片坐标，另有 [BSP](https://github.com/Roboparty/roboparty_build/blob/main/config/boards/robopi2.conf) 和 [CAN 桥接固件](https://github.com/Roboparty/roboparty_EtherCANFD) | [官方答疑](https://roboparty.com/contact)确认没有原生可编辑电路工程，V1.6.1pro 的 BSP 目标、DDR 配置待开放，空板首次烧录流程不公开。优先买预烧录、已验证主板和 CM5 |
| 电源 | [供电架构](https://github.com/Roboparty/RP1_hardware/blob/main/00_Docs/RP1_Hardware_Architecture.pdf)、热插拔板、MCAP、充电板、[BMS 发行包](https://github.com/Roboparty/roboparty_bms/tree/v1.6.0/firmware) | 还缺 CAP 生产资料、主电池拆售条件及一套配套交付的电源固件。核对后再采购，勿按电压自行搭配 |
| 装调与步态 | [部署框架](https://github.com/Roboparty/roboparty_deploy/blob/main/README_CN.md)、[训练库](https://github.com/Roboparty/roboparty_train/blob/main/README_CN.md)、[试验资料](https://github.com/Roboparty/RP1_TEST) | RP1 部署专章仍标为即将发布。厂商不提供完整出厂标定、工装和产测流程。需要自己建立关节和并联踝几何基准、整机校准和验收流程 |

### 电路板和线束中的实际问题

- [主控 MAIN](https://github.com/Roboparty/RP1_hardware/tree/main/02_PCB/03_RBE-MAIN-RK3588S)要求六层、沉金、树脂塞孔和 ±5% 阻抗控制。13 款有独立物料表的板各取一块，共 1,652 个主表位号，与贴片坐标逐板比对一致，含不装件。MAIN 有 628 位，29 位标为不装。[电池转接板](https://github.com/Roboparty/RP1_hardware/tree/main/02_PCB/09_RBE-PWR-MINGMEI-BC)只有贴片表中 U1 的型号可查，未见独立板级 BOM。位号一致不能排除选料错误。
- [IMU 板 BOM](https://github.com/Roboparty/RP1_hardware/blob/main/02_PCB/10_RBE-SENS-IMU/01_BOM_IMU_2026-09-09.xlsx)的 U3 只写 HI05XX。R1、R15、R17 写 1 kΩ，R6 写 510 Ω，厂家料号却同填 0402WGF330JTCE，[立创商城](https://item.szlcsc.com/25848.html)对应 33 Ω。先请设计方确认，不能自动导入代采。
- 两版每台均列 **E313 CAP 两块、E057 MCAP 两块**。[厂商答疑](https://roboparty.com/contact)称两者不可互换，缺的 CAP 资料可申请临时提供。总表 E226 背部接口板与 [BACKHUB](https://github.com/Roboparty/RP1_hardware/tree/main/02_PCB/12_RBE_PWR_BACKHUB) 的 E191 编号不同。其 U7 与[充电板](https://github.com/Roboparty/RP1_hardware/tree/main/02_PCB/11_RBE_PWR_140WCHG) U3 是 STM32F103C8T6，[工厂固件清单](https://github.com/Roboparty/roboparty_repo/blob/main/scripts/firmware-manifest.json)没有按这两款板单列固件。要求提供版本映射或成品板。
- 厂商称四路 USB 转 CAN FD 专用转接板硬件未公开，未推荐量产验证过的市售替代品。同时，MAIN 表中已有 HPM5E31 和五个 ISO1044，[控制配置](https://github.com/Roboparty/roboparty_inference/blob/49c7872c9dbb61de4b54799569d3e91d5022f4a4/robots/rp1_24dof/robot.yaml)按四路关节总线和单独的 IMU 接口工作。需先核实具体主板集成范围。预算未直接叠加一套外置 CAN 盒，E263 主控接线完成板也暂并入 E278。
- [线束分表](https://github.com/Roboparty/RP1_hardware/blob/main/03_Harness/RP1_Harness_BOM.xlsx)列 42 种 60 根，含交互头线，目录有 43 份加工图。整机总表“线材”项为 51 / 59 根。BODY04 总表 2 根、分表 1 根，LEG04 两腿总表 4 根、分表 2 根，E308 主控供电线在分表未见同名项。E130 电池供电线在总表归入电气。依装配逐根核对，切勿直接将两张表相加。
- [现款 PRO 答疑](https://roboparty.com/contact)指定明美 LB-13S2P 磁吸主包，46.8 V、6 Ah，带匹配 BMS。两版总表各列一个主包和两只小包。答疑中的小包为 14.8 V、450 mAh。[白皮书第 26 页附近](https://assets.roboparty.com/web/documents/rp1/white-paper-20261026-v3/RP1_White_Paper_CN.pdf#page=26)另有 10 Ah 主包、30 V 备用路径的表述。应向供方确认同一批次整套规格、保护与通信参数，不能据此推导接法。

### 行走策略是否能直接使用

[24 轴目录](https://github.com/Roboparty/roboparty_inference/tree/49c7872c9dbb61de4b54799569d3e91d5022f4a4/robots/rp1_24dof)列 7 个 ONNX，[28 轴目录](https://github.com/Roboparty/roboparty_inference/tree/49c7872c9dbb61de4b54799569d3e91d5022f4a4/robots/rp1)列 2 个。读取两版默认和 rough 共 4 个文件的静态输入输出，分别为 243 → 24 和 279 → 28，匹配相应配置，均不含交互头和手指输出。检查范围为文件与张量维度，未跑仿真、模型推理或实机。

[机器人描述](https://github.com/Roboparty/RP1_description/tree/93cf6cd84316be6446e8f04e9013b4c0f6c40e45/urdf)中的四个 URDF 按独立活动关节计为 24、28、28 和 40，最后一个含双手、不含活动头。运行时分开处理头和手。校零用的 [24 轴](https://github.com/Roboparty/roboparty_deploy/blob/main/scripts/config/set_zero_rp1_24dof.yaml)和[28 轴](https://github.com/Roboparty/roboparty_deploy/blob/main/scripts/config/set_zero_rp1.yaml)配置存在，但[脚本默认项](https://github.com/Roboparty/roboparty_deploy/blob/main/scripts/set_zero.py#L157)为 RPO。实物的安装方向、关节顺序、零偏、并联踝、IMU 外参以及质心惯量都需重新核验。


## 3　机械资料能否拿去加工

按 [2026 年 12 月 11 日硬件仓库快照](https://github.com/Roboparty/RP1_hardware/tree/936f8093f4adda0b36ef148b354b6b2378538a1e)读取两份整机表的“总BOM”，将同料号数量相加，剔除无料号的组件标题。24 轴、28 轴分别有 279、295 个有编号条目，含航空箱。以[加工表](https://github.com/Roboparty/RP1_hardware/blob/main/01_Mechanic/02_Manufacturing/01_CNC/RP1_CNC_BOM.xlsx)、[打印表](https://github.com/Roboparty/RP1_hardware/blob/main/01_Mechanic/02_Manufacturing/02_3D_Printing/RP1_3D_Print_BOM.xlsx)、[橡胶表](https://github.com/Roboparty/RP1_hardware/blob/main/01_Mechanic/02_Manufacturing/03_Rubber/RP1_Rubber_BOM.xlsx)分类，另补 M712 和 M931 两件泡棉。简写 M716、A18、E313 分别指 YCL.M000716、YCL.A000018、YCL.E000313。

| 制造分组 | 24 轴 种 / 件 | 24 轴估价 | 28 轴 种 / 件 | 28 轴估价 |
|---|---:|---:|---:|---:|
| CNC 表内物料 | 94 / 127 | 32,775 | 99 / 141 | 35,095 |
| 原定 3D 打印 | 33 / 44 | 656 | 37 / 52 | 680 |
| 橡胶及造型手 PU | 8 / 10 | 855 | 6 / 8 | 525 |
| 发泡件 | 2 / 2 | 130 | 2 / 2 | 130 |
| **合计** | **137 / 183** | **34,416** | **144 / 203** | **36,430** |

CNC 组实际包含 116 / 130 个金属件，分别估 28,845 / 31,165 元。其余为两套热压连杆约 1,300 元、五件 PC 约 2,110 元、PU 脚面和 TPU 鞋垫约 520 元。24 轴总表的 129 件 CNC 中，两只造型手主体 M371/M375 按制造分表移入 PU A95 橡胶组，仅计一次。

### 文件实查

[机械制造目录](https://github.com/Roboparty/RP1_hardware/tree/main/01_Mechanic/02_Manufacturing)下共 172 个 STEP，全部按 Git 对象哈希核对。两版结构合并 150 种料号，其中 148 种找到同号 STEP，另 24 个文件没有对应到这两版清单，不计入单台用量。用 OCCT 7.9.3 读取并检查实体数量与拓扑。

| 范围 | 单实体通过 | 多实体通过 | 转换有实体但拓扑报警 | 无有效实体 | 无同号 STEP |
|---|---:|---:|---:|---:|---:|
| 24 轴 | 123 | 3 | 8 | 1 | 2 |
| 28 轴 | 129 | 3 | 9 | 1 | 2 |
| 两版合并去重 | 135 | 3 | 9 | 1 | 2 |

- **M663 大腿本体 ×2**。[STEP 原件](https://github.com/Roboparty/RP1_hardware/blob/main/01_Mechanic/02_Manufacturing/01_CNC/Common/YCL.M000663%20大腿本体（量产）.STEP)确实声明了实体，OCCT 7.9.3 未能转换，8.0 复核也没有得到面或实体。单独提取同号原生 SLDPRT，压缩包 CRC 校验通过，未用 SolidWorks 重建。应由具备相应环境的工厂重新导出、核对孔距和配合面。不能据读取报警断言原设计损坏。
- **A18 / A19 左右热压连杆总成**。没有同总成号 STEP。[源包目录](https://github.com/Roboparty/RP1_hardware/releases/tag/v0.1.1)含 M268/M269/M282/M283 长短连杆零件，仍需确认端部件清单、装配后中心距、配合公差、压装与检验要求。询价时确认是否含两端组件。
- **九个拓扑报警件**为 M312、M448、M452、M481、M642、M667、M670、M674、M926，其中 M312 仅用于 28 轴。应在厂商 CAD/CAM 中逐件复核。通过检查的三个多实体文件是 M711、M716、M717。
- **材料冲突**。[CNC CMF 第 7、70 项](https://github.com/Roboparty/RP1_hardware/blob/main/01_Mechanic/02_Manufacturing/01_CNC/CMF说明/RP1_CNC_CMF_Specification.xlsx)把髋关节限位环 M234 和脚板 M722 均标作 6061，制造 BOM 分别写冷拔 1045 钢、7075 铝。[白皮书第 18 页](https://assets.roboparty.com/web/documents/rp1/white-paper-20261026-v3/RP1_White_Paper_CN.pdf#page=18)支持钢制限位、7075 足板。预算先依制造表，开工前须书面确认材料及状态。
- **料号冲突**。把手胶套在总表为 M395、橡胶表与 STEP 为 M359、原生目录候选为 M707。按同用途映射一次后，预算与两份总表中所有有料号项的数量相符，几何等效仍待确认。M331 总表写雷赛灵巧手，制造表写 RP Hand，M790 文件名写交互头，打印表用于运控头。M787 在 CNC 的 CMF 中被写成头主体，打印清单为遮挡盖，主体是 M926。

## 4　单台采购和加工估价

### 关节模组

以[官方规格](https://roboparty.com/documents/ROMOMO)和整机总表的批次核对为前提。[官方预订入口](https://roboparty.com/store/pre-order?product=joint-modules&quantity=1)未核到国内成交价。[AIFITLAB 公开售价](https://aifitlab.com/collections/roboparty-romomo-motor)供反推量级，库存与具体版本需另核。表中单价全是预算输入。

| 型号 | 旧表 / 新规格书 D 号 | 跨境标价 | 国内估计单价 | 24 轴 | 28 轴 |
|---|---|---:|---:|---:|---:|
| [RMM6562-2E](https://roboparty.com/documents/ROMOMO?doc=romomo-6562&lang=zh) | 002 / 020 | $345 | 1,725 | 12 | 12 |
| [RMM8463-2E](https://roboparty.com/documents/ROMOMO?doc=romomo-8463&lang=zh) | 003 / 027 | $418 | 2,090 | 4 | 4 |
| [RMM10062-2E](https://roboparty.com/documents/ROMOMO?doc=romomo-10062&lang=zh) | 001 / 031 | $492 | 2,460 | 8 | 8 |
| [EDU5552-2C](https://roboparty.com/documents/ROMOMO?doc=edu-5552&lang=zh) | 040 / 048 | 未核到 | 1,500 | 0 | 4 |
| **模组合计** | | | | **48,740 元** | **54,740 元** |

[厂商 FAQ](https://roboparty.com/contact)确认 RZW5552-2C 改名为 EDU5552-2C，交互头另外使用两个。[8463 商品页](https://aifitlab.com/collections/roboparty-romomo-motor/products/roboparty-romomo-8463-motor)标题和部分正文型号不符，五轴臂表的 10062 名称末尾少 E，原生目录还出现 RMM5552-2E 文件名。不能只按四位数字下单。

共同的 24 个模组标价合计 9,748 美元。用[同渠道达妙起价](https://aifitlab.com/collections/damiao)与 [Open Sprite 电机清单](https://github.com/TonyInvent/open_sprite_BOM/blob/main/nvidia-jetson.html)按内置系数还原的人民币估值做类比，3507、4310P、4340P、6248P 的数值比分别为 610/120、749/155、949/175、1200/265，中位约 4.96，取 5 作国内预算系数。**这个系数是跨品牌的价格假设，不能当作汇率或承诺折扣。** EDU5552 的 1,500 元为单独占位。按[12 月 15 日中间价](https://www.xinhuanet.com/20261215/e380a3a2cc304adaac46324a90b024f5/c.html) 6.7066，24 个模组按美元原价折合约 65,376 元，未计运税。实际拆售报价可能超出这一区间。

### 国内加工依据

[同团队上一代 ATOM-01 原表](https://github.com/Roboparty/roboto_origin/blob/main/assets/BOM_EN.md)前 25 行共 68 件金属 CNC 合计 15,670 元，单件大腿 1,500 元、小腿 1,600 元、髋部固定件 1,800 元。RP1 按零件拆分方式、材料、外廓和装夹难度分类估价，钢限位件 85–95 元、铝抱箍 150 元、手臂分体 280 元、大腿下本体 570 元、小腿半壳 850 元、躯干框架 1,850 元。金属组平均 249 / 240 元每件，与上一代约 230 元的量级接近。

[嘉立创加工说明](https://www.jlc.com/portal/factoryVisitDetails/42896)与[东莞中制手板参考](https://zhongzhirp.com/list_79/608.html)用于判断装夹、工时和表面处理。估价按同批多件询价、基础处理和单件样件工艺，不含专用模具、全套外观喷涂、检测报告和工程设计费。若软胶件要求单独开模，需要重算。

### 预算合计

| 项目 | 24 轴 | 28 轴 | 说明 |
|---|---:|---:|---|
| 关节模组 | 48,740 | 54,740 | 按已装配模组 |
| 结构、打印、橡胶与泡棉 | 34,416 | 36,430 | 见上文 150 个合并料号 |
| 板卡与计算 | 7,455 | 7,855 | 含 MAIN 1,850、背板 1,500、IMU 750、CM5 800 等占位 |
| 主备电源 | 2,800 | 2,800 | 主包 2,300、小包 125 × 2、适配器 250，充电板计入板卡 |
| 定制线束 | 1,965 | 2,285 | 按 35 或 55 元每根，按总表分类 |
| 其他电气与附件 | 1,152 | 1,152 | 手柄、连接器、散热与网络等 |
| 标准件与吊具 | 1,656 | 2,011 | 含交叉滚子轴承、衬套、吊绳等 |
| 台架、工具、运费与联调 | 4,950 | 4,950 | 依次为 1,600、950、1,200、1,200，可按已有设备扣减 |
| **预留前小计** | **103,134** | **112,223** | 自用省去航空箱 |
| **含 15% 返工预留** | **118,604** | **129,056** | 按未取整明细计算 |

板卡价格按少量打样的材料、贴装及起订分摊预估，参考[嘉立创 SMT 收费构成](https://www.jlc.com/portal/server_guide_4018.html)。[CM5 8+32 历史创客价](https://www.ithome.com/0/778/862.htm)为 639 元。定制电池、主板、线束和其他构件均未获得 RP1 实报。未计人工、工作站、训练显卡、3D 打印机购置、全面重新设计电控及重复摔机的维修成本。

**近似 PRO 增量。** 以 28 轴版为底，保留原运控头作备件。两只头部模组 3,000 元，交互头结构、屏幕、音视频及配套板线预留 2,300 元。[RP Hand 跨境价](https://aifitlab.com/collections/robotic-hand/products/roboparty-rp-hand)按每只 1,550 美元乘 5，双手 15,500 元，国内实际价需核[原厂渠道](https://roboparty.com/products/rp-hand)。[Orin NX 16G 单模组](https://www.iceasy.com/self-sale)参考 7,799 元，载板、存储和散热再留 1,500 元。总增量 30,099 元，含预留约 **163,670 元**。这里误差比基础版大，尤其是双手和头部。

**价格波动。** 只改变两项，其余维持不动，均留 15%。若关节按基准的 90%、CNC 组按 75%，24 / 28 轴约 10.36 / 11.27 万元。若关节按基准的 1.34132 倍、CNC 组按 135%，则约 15.09 / 16.47 万元。腕部也统一按比例变化。两组是假设场景，未包含买不到专用件导致的改版。

**何时比 9.9 万元便宜。** 24 轴的关节与 CNC 组合计 81,515 元，占预留前小计约 79%。如果拿得到内测价，其余按本表保持不变，关节整套必须降到约 44,606 元才可在预留前打平，保留 15% 时则须约 31,693 元。若已有全部工具且无需任何其他杂项，扣除 4,950 元后小计仍约 98,184 元。此时省下的钱很难覆盖装配调试的时间。

## 5　3D 打印替代的优先级

### 先把已经指定打印的件做好

[打印 BOM 与模型](https://github.com/Roboparty/RP1_hardware/tree/main/01_Mechanic/02_Manufacturing/02_3D_Printing)共 37 种，两版均有对应 STEP。使用原有桌面机，按实体等效体积估计耗材，没有假定低填充带来的节省。

| 原定材料 | 24 轴件数 | 28 轴件数 | 例子与处理 |
|---|---:|---:|---|
| ABS | 28 | 32 | M298 大臂盖、M435 大腿盖、M443 小腿盖、M709 背板壳。M711 主板支架含 4 个独立热熔螺母实体，先分离 |
| PLA | 12 | 16 | M250、M270、M333、M335、M338、M661 等压线块与线卡，核对温升、振动和线材磨损 |
| UFS9002 树脂 | 2 | 2 | M790 面部、M926 头主体。可用 FDM 做外观和装配验证，主体有拓扑报警 |
| 材质待确认 | 2 | 2 | M976、M977 明美充电仓上下壳。先核绝缘、阻燃、耐热和装配，不建议直接用普通 PLA 做带电成品 |

按[湘潭大学 ABS 单价](https://czgl.xtu.edu.cn/jjcjgg/5906.chtml) 70 元/kg、[PLA 单价](https://czgl.xtu.edu.cn/jjcjgg/5907.chtml) 84 元/kg，密度分别假定 1.05、1.24 g/cm³。扣除 M711 的嵌件后，24 / 28 轴的 ABS 合计约 282 / 302 cm³，PLA 约 22 / 24 cm³。另加 30% 支撑及损耗，纯料约 30 / 32 元。计入逐件耗损后预算 136 / 160 元。另按[通用 SLA 量级](https://zhongzhirp.com/list_79/608.html) 0.55 元/g 估两只树脂件合计 320 元，充电仓另留 200 元。全部原定打印件总预算 656 / 680 元。

37 种打印件都做了临时三角网格转换检查。OCCT 线性偏差 0.05 mm、角度偏差 0.25 rad，剔除重复顶点的退化三角形后按顶点坐标严格匹配，M976、M977 分别有 58、20 条未配对边。需复查切片、水密性及壁厚。这个结果与切片软件自动修复后的状态可能不同。

### 加工件改打印的候选

| 优先级 | 料号和位置 | 试制建议 | 预算效果 |
|---|---|---|---:|
| 最先尝试 | M948 侧边线槽，原 AL5052 | 外廓约 15 × 26 × 25 mm。核实接地、阻燃、最小壁厚与防磨后试做，检验走线和固定 | 70 → 12 元，差 58 元 |
| 最大潜力 | M716 后壳、M717 前壳，原 PC | 先用 ABS/ASA 验证空间与卡扣，功能件还需验证热、冲击、散热、电池拆装和紧固。原 PC 和层间打印件性能不同 | 1,600 → 160 元，差 1,440 元 |
| 只建议先打样 | M237/238/289/437 髋腰盖板、M485/486/946/947 腿部盖板、M373/376 保护手盖、M243 风机固定块 | 先查是否兼作结构拉结、散热、限位和保护，确认活动间隙和紧固点，再考虑换材 | 未计节省 |
| 柔性件试装 | M371/375 保护手、M723 脚面、M925 鞋垫、M705/706/743 胶塞 | TPU 可试外形。硬度相近不能说明摩擦、压缩回弹、密封或跌落缓冲相同。行走先保留原鞋垫 | 未计节省 |
| 保留原工艺 | M704 框架、M722 脚板、髋腰主件、关节抱箍、四肢主体、法兰、轴承座、十字轴、限位件、热压连杆和提手 | 金属件可打印不承力的检具和装配样，不建议用桌面 FDM 件承载步行或吊装。M713 缓冲支架、M746 卡扣和 EPP 吸能件也需单独验证 | 未计节省 |

**前后壳怎样估。** [M716](https://github.com/Roboparty/RP1_hardware/blob/main/01_Mechanic/02_Manufacturing/01_CNC/Common/YCL.M000716-03%20kickme版本躯干后壳.STEP) 主体约 252.1 × 345.4 × 92.4 mm，369.52 cm³，另有 14 个小实体。[M717](https://github.com/Roboparty/RP1_hardware/blob/main/01_Mechanic/02_Manufacturing/01_CNC/Common/YCL.M000717-03%20kickme%E7%89%88%E6%9C%AC%E8%BA%AF%E5%B9%B2%E5%89%8D%E5%A3%B3.STEP) 主体约 252.1 × 344.5 × 106.2 mm，333.50 cm³，另有 16 个小实体。先分开核对 30 个疑似嵌件，勿整组直接切片。256 mm 平台按原姿态放不下，需验证摆放或分件方案，拼接后还要核对接缝与保护能力。

两个主壳按实体等效加 30% 估算约 0.96 kg ABS，耗材约 67 元，另计分件、试错和嵌件等合计预留 160 元。壳和线槽全部通过验证后，理论差额约 **1,498 元**，只占 24 轴预留前小计的 1.45%。若仍要再做 PC 成品，试打费应视为新增成本。换材后按[白皮书第 23 页](https://assets.roboparty.com/web/documents/rp1/white-paper-20261026-v3/RP1_White_Paper_CN.pdf#page=23)核对质量、质心和惯量，更新仿真模型。

## 6　建议的首批投入顺序

1. **先获得供应确认。** 请厂商按 24 或 28 轴明确回复关节套价、批次、固件、预烧录主控及匹配镜像、背板与 CAP/MCAP、电池和充电组件能否拆售。要求说明空板损坏后的恢复方式、零位基准和可提供的标定服务。拿不到时先评估更换整套电控的工作量。
2. **让加工厂先评审难件。** 提交 M663 的原生文件及重新导出的 STEP，核 M722、M234 材料，询问 A18/19 交付范围。再拿 M704 框架、M447/448/452/453 小腿分体和一对关节抱箍询价，明确材料、配合、表面处理、检测与返工责任。
3. **先做一个能发现问题的子系统。** 只做桌上静态验证时，优先 M948 和 M711，再做躯干局部的主板、背板、走线与电池空间样件。原厂关键电子件有着落后，再核对单个关节反馈及控制接口。若目标是行走，下一笔投入放在单腿并联踝和标定工装。若目标是遥操作，先验七轴臂和腕部转接件。五轴臂所需模组按 1 × 8463 + 4 × 6562 估约 8,990 元，七轴臂再加 2 × EDU5552，约 11,990 元，仅含模组。
4. **整机投入由前面验证结果决定。** 未解决供货、几何、固件和标定前不建议一次性加工全套。首台若以尽快做步态、数采和策略研究为目的，可先比较原厂含税合同价与自制全成本。

### 调研边界

本次读取公开文件和供应页面，核对制造 STEP、BOM、板级位号、模型形状、线束和部分软件配置。SolidWorks 仅核对发布包目录、同号件与 M663 文件校验，未重建整机装配，未完成运动干涉、加工公差、有限元、疲劳或实物验证。未上传图纸、联系供应商、下单、运行控制程序或进行上电测试。预算附件的采购与加工表 G 列可替换单价，单台预算 G7 调整预留率，升级与打印替代单列。
