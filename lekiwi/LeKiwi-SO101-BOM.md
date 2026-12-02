# LeKiwi 底盘增购与打印清单

按手上已有一条装好的 SO-101 从臂整理。官方 LeKiwi 顶板有原版 SO-101 底座孔位，从臂连原底座可直接安装。已有主臂也可继续用于遥操作。[官方装配指南](https://github.com/SIGRobotics-UIUC/LeKiwi/blob/efa608d7ee5a495a4803b1d28cd0c955b4f1e033/Assembly.md#3-top-plate-assembly)

## 通用采购件

| 物料 | 数量 | 规格和复用条件 |
| --- | ---: | --- |
| 全向轮 | 3 | 4 英寸，约 100 mm。原设计轮毂以 VEX 为基准，买替代件时核对两颗 M4 螺钉的安装孔位 |
| 轮驱动舵机 | 3 | Feetech 3215 系列串行总线舵机。低压套件用 STS3215，12 V 套件用对应 12 V 规格 |
| 驱动舵机舵盘 | 3 | 与所选舵机齿轴和打印轮毂匹配。购买舵机时核对是否随货附带 |
| USB 串行舵机控制板 | 1 | 官方方案一块板接从臂和三轮。现有从臂板可在供电、电流能力和总线兼容时复用 |
| 舵机总线线与 USB 数据线 | 1 组 | 至少备齐轮驱动接线和控制板到电脑、Hub 或树莓派的 USB 数据线，随件线材可复用 |
| 紧固件 | 1 组 | M2、M3、M4。具体尺寸见下表 |
| USB 相机 | 2 | 官方视觉配置为底盘前视 1 个、腕部 1 个。已有相机可复用，支架按外壳与孔位选择 |
| PLA | 按切片估算 | 官方用通用 PLA 测试 |

参考型号和中国区采购链接见 [官方 BOM](https://github.com/SIGRobotics-UIUC/LeKiwi/blob/efa608d7ee5a495a4803b1d28cd0c955b4f1e033/BOM.md)。同一总线的舵机共享供电，先查看现有从臂舵机铭牌与电源规格，再确定轮舵机和电源。官方把低压无线套件命名为「5V 版」，链接中的低压舵机商品标称 7.4 V。LeRobot 的默认电机 ID 为从臂 1–6、三轮 7–9。[LeRobot 配置文档](https://huggingface.co/docs/lerobot/lekiwi)

## 按版本补齐电源和主机

| 版本 | 除通用件外需要补齐 | 官方中国区底盘参考价 |
| --- | --- | ---: |
| 有线 | USB Hub ×1、支持数据的 USB-C 延长线 ×1、匹配舵机和控制板的外置电源 ×1、按接线选 USB-C 转 DC 线 ×1。由电脑运行 LeRobot | ¥963.9 |
| 无线 5V 套件 | Raspberry Pi 5 4 GB ×1、microSD ×1、官方 BOM 所列 20,000 mAh／85 W 移动电源 ×1、短 USB-C 线 ×2、USB-C 转 DC 线 ×1 | ¥1,571 |
| 无线 12V 套件 | Raspberry Pi 5 4 GB ×1、microSD ×1、12 V 电池 ×1（官方 BOM 标注 5 A）、12 V 转 5 V／5 A USB-C 降压模块 ×1、DC 电源接头 ×1、快接端子一组（正负极各一只） | ¥1,501 |

官方有线配单使用低压 STS3215。从臂为 12 V 时，按现有硬件匹配同电压轮舵机及外置供电。价格是官方清单的底盘参考总价，未计打印成本和现有零件折抵。[官方 BOM](https://github.com/SIGRobotics-UIUC/LeKiwi/blob/efa608d7ee5a495a4803b1d28cd0c955b4f1e033/BOM.md) · [有线配置](https://huggingface.co/docs/lerobot/lekiwi)

### 常用紧固件

| 规格 | 基础数量 | 用途 |
| --- | ---: | --- |
| M2×5 自攻螺钉 | 12 | 驱动舵机固定，每轮 4 颗 |
| M3×12 机牙螺钉 | 16，另按选件增加 | 底板到电机座 12 颗，顶板到电机座 4 颗。另备控制板、电池座固定用 4 颗及树莓派壳固定用 2 颗，按版本取用 |
| M4×12 机牙螺钉 | 6 | 打印轮毂到全向轮 |
| M3×16 机牙螺钉 | 6，另按选件增加 | 舵盘到打印轮毂。12 V 降压模块另需 2 颗及配套 M3 螺母 |
| M3×6 机牙螺钉 | 3 | 舵盘中心固定 |
| M3×20 机牙螺钉 | 4 | 原版 SO-101 底座到顶板 |
| M3 螺母与相机螺钉 | 按选件 | 底板控制板／电池固定座和不同相机支架的用量见装配步骤 |

Arducam 支架另用 M2.5×12 ×4、M2×5 自攻 ×4。官方成品 Webcam 支架另用 M3×12 ×1、M3×35 ×2、M3 螺母 ×3。相机孔位以手头实物为准。[官方装配步骤](https://github.com/SIGRobotics-UIUC/LeKiwi/blob/efa608d7ee5a495a4803b1d28cd0c955b4f1e033/Assembly.md)

## STL 打印数量

| 用途 | ZIP 内文件（位于 `3DPrintMeshes/`） | 份数 |
| --- | --- | ---: |
| 底板 | `base_plate_layer1.stl` | 1 |
| 顶板 | `base_plate_layer2.stl` | 1 |
| 电机座 | `drive_motor_mount_v2.stl` | 3 |
| 轮毂 | `servo_wheel_hub.stl` | 3，开支撑 |
| 控制板座 | `servo_controller_mount.stl` | 1 |
| 有线版 | `wired_specific/cable_holder v0.stl`、`wired_specific/usb_connector_case v1.stl` | 各 1 |
| 无线版树莓派外壳 | `pi_case_top.stl`、`pi_case_bottom.stl` | 各 1 |
| 无线 5 V 套件电源座 | `5v_specific/5v_power_bank_holder.stl` | 1 |
| 无线 12 V 套件电池座 | `battery_mount.stl` 或 `battery_mount_eu.stl` | 按实物尺寸选 1 |
| Arducam 前视／腕部相机座 | `base_camera_mount.stl`、`wrist_camera_mount.stl` | 各 1 |
| 官方成品 Webcam 前视／腕部相机座 | `webcam_mount/` 中的 3 个 STL | 各 1，含夹爪上的安装件 |
| SO-101 改款底座 | `modified_base_arm.stl` | 可选 1，开树状支撑。已有原版底座时可跳过 |

通用底盘共 9 个打印件。底板模型的平放尺寸约 215.9 × 212.9 mm，顶板约 215.9 × 209.0 mm。切片时还要给裙边或贴边留空间。官方参考切片参数为 PLA、0.2 mm 层高、15% 填充。ZIP 附带两个 Webcam 支架的 STEP 源文件，打印用同名 STL。[官方打印指南](https://github.com/SIGRobotics-UIUC/LeKiwi/blob/efa608d7ee5a495a4803b1d28cd0c955b4f1e033/3DPrinting.md) · [官方模型目录](https://github.com/SIGRobotics-UIUC/LeKiwi/tree/efa608d7ee5a495a4803b1d28cd0c955b4f1e033/3DPrintMeshes)
