基于 RT-Smart AI / CanMV K230 的光伏智能追光与污渍检测系统
> **Solar Tracking & Stain Detection for Photovoltaic Panels**  
> 基于 CanMV K230、KPU、AI2D、摄像头、BMP280、OLED 与双自由度云台构建的光伏智能运维原型系统。
---
0. 作者与项目说明
本项目完成于作者大二阶段，是作者第一次参加嵌入式设计类比赛时完成的工程实践作品。
项目的目标并不是做一个已经达到工业量产标准的光伏运维设备，而是尝试把课堂上相对独立的知识真正组合起来，包括：
嵌入式系统开发；
MicroPython / CanMV；
K230 端侧 AI 推理；
KPU 神经网络加速；
AI2D 图像预处理；
目标检测模型部署；
摄像头双通道图像处理；
I2C 外设驱动；
BMP280 环境数据采集；
OLED 显示；
OSD 图形叠加；
光敏检测与电压差分；
MG996R 舵机控制；
二自由度机械云台；
PCB 设计与硬件联调；
多模块异常处理与系统稳定性优化。
因此，本仓库既是一个比赛项目，也是一次比较完整的嵌入式软硬件联合开发记录。
> **说明：** 当前上传的主程序代码重点包含“污渍检测 + BMP280 + OLED + 实时显示”部分；比赛完整作品中还包含“光敏电压差分 + 双 MG996R 云台追光”硬件子系统。当前这份主程序中没有出现 MG996R / PWM / 光敏 ADC 的控制代码，因此 README 中会明确区分“当前代码已实现功能”和“比赛完整原型系统功能”，避免把未出现在当前程序里的内容误写成同一份代码已经实现。
---
1. 项目背景
太阳能光伏板的实际发电效率会受到多方面因素影响，其中比较直观的两类问题是：
光伏板入射角度不理想：太阳位置随时间变化，如果光伏板角度固定，无法始终保持较好的入射角；
光伏板表面受到遮挡：鸟粪、落叶、树枝、纸片等异物会遮挡有效受光面积，影响局部发电能力，并增加人工巡检成本。
本项目围绕这两个问题设计了一套光伏智能运维原型系统：
一方面通过摄像头和端侧目标检测模型识别光伏板表面污渍；
另一方面通过光敏差分模块和二自由度舵机云台完成追光；
同时采集温度、气压等环境数据，并通过 LCD / CanMV IDE / OLED 输出系统状态。
系统希望形成如下闭环：
```text
环境 / 图像感知
       ↓
数据预处理
       ↓
AI识别 / 光照方向判断
       ↓
状态评估
       ↓
清洁建议 / 姿态控制
       ↓
实时显示与后续运维
```
---
2. 系统主要功能
2.1 当前代码已经实现的功能
当前主程序中已经可以看到以下完整功能链路：
AI 污渍检测
摄像头实时采集光伏板图像，在 K230 端完成：
```text
Camera
  ↓
RGB888 Planar
  ↓
AI2D Resize + Padding
  ↓
KPU KModel Inference
  ↓
Anchor-based Post Process
  ↓
Confidence Filtering + NMS
  ↓
Bounding Box / Label / Confidence
```
当前定义了 4 类污渍：
类别	Label	清洁优先级	当前策略
鸟粪	`Droppings`	1	立即清洁
落叶	`Leaves`	2	尽快清理
树枝	`Branch`	3	中等优先级
纸张	`Paper`	4	低优先级
无污渍	-	5	无需处理
程序中的优先级映射：
```python
STAIN_PRIORITY = {
    "Droppings": 1,
    "Leaves": 2,
    "Branch": 3,
    "Paper": 4
}
```
清洁建议：
```python
CLEANING_ADVICE = {
    "Droppings": "立即清洁！具有腐蚀性",
    "Leaves": "尽快清理，避免堆积",
    "Branch": "中等优先级，可安排清理",
    "Paper": "低优先级，最后处理"
}
```
当同一帧存在多个污渍目标时，程序遍历全部检测框，并取数值最小的优先级作为当前最高处理等级。
---
BMP280 环境数据采集
当前代码通过 I2C 读取 BMP280：
温度；
大气压强。
代码会读取 BMP280 校准寄存器，并按照补偿公式计算实际温度和气压。
同时增加了数据范围检查：
```python
if pressure < 300 or pressure > 1100 or temperature < -40 or temperature > 85:
    raise ValueError("传感器读数超出有效范围")
```
并使用：
```python
last_valid_pressure
last_valid_temperature
```
保存最近一次有效数据，使短时间 I2C 异常不会直接让整个 UI 数据失效。
> **技术说明：BMP280 本身不提供湿度测量。** 比赛报告部分文字中出现过“温湿度与大气压”的描述，但当前上传代码实际实现的是**温度 + 气压**。如果后续确实需要湿度，可更换为 BME280、SHT30/SHT31 等传感器。
---
OLED 独立显示
系统使用 I2C OLED，默认地址：
```text
0x3C
```
当前 OLED 用于显示：
```text
Stain Monitor
Temp: xx.x C
Press: xxx.x hPa
```
程序没有依赖现成高级 UI 库，而是直接实现了：
OLED 初始化命令；
命令发送；
数据发送；
清屏；
光标定位；
字符绘制；
字符串绘制；
浮点数显示；
6×8 点阵 ASCII 字库。
OLED 使用单独线程运行：
```python
_thread.start_new_thread(oled_thread, ())
```
这样可以避免 OLED 刷新直接阻塞主 AI 推理循环。
---
实时 OSD 检测界面
主显示界面由视频层与 OSD 层组成：
```text
┌─────────────────────────────┐
│        OSD 图形叠加层        │
│ 优先级 / 检测框 / 传感器数据 │
├─────────────────────────────┤
│        摄像头视频层          │
│      原始实时视频画面        │
└─────────────────────────────┘
```
OSD 当前显示内容包括：
当前最高优先级污渍；
清洁等级；
清洁建议；
各优先级污渍数量；
检测框；
类别名称；
置信度；
温度；
气压。
颜色映射：
```python
PRIORITY_COLORS = {
    1: (255, 0, 0),       # 红色
    2: (255, 165, 0),     # 橙色
    3: (255, 255, 0),     # 黄色
    4: (0, 255, 0)        # 绿色
}
```
这种设计让“AI 检测结果”不只是模型输出，而是进一步转化为用户能够快速理解的运维信息。
---
2.2 比赛完整原型系统包含的功能
比赛报告中的完整硬件原型还包含：
自制光敏电压差分 PCB；
双 MG996R 舵机；
二自由度 U 型梁云台；
双光伏板结构；
自动追光实验。
基本原理：
```text
                  太阳光
                     ↓
               光敏器件阵列
                     ↓
             不同方向光照差异
                     ↓
              电压差分模块
                     ↓
              方向 / 偏差判断
                     ↓
              MG996R 舵机
                     ↓
             二自由度云台运动
                     ↓
              光伏板角度修正
```
比赛阶段采用光敏器件产生的电压差判断光源偏移方向，再控制云台进行角度修正。
---
3. 总体系统架构
3.1 分层架构
系统可以划分为 4 层：
```mermaid
flowchart TB
    A[应用与交互层<br/>LCD / CanMV IDE / OLED / 日志] --> B[业务逻辑层<br/>污渍优先级 / 清洁策略 / 状态统计]
    B --> C[算法与数据处理层<br/>AI2D / KPU / 后处理 / 传感器补偿]
    C --> D[硬件与驱动层<br/>K230 / Camera / I2C / BMP280 / OLED]

    E[比赛追光子系统<br/>光敏差分 / MG996R / 二自由度云台] --> D
```
硬件与驱动层
主要负责：
摄像头初始化；
图像通道配置；
LCD / HDMI 显示；
I2C 总线；
OLED；
BMP280；
媒体资源管理。
算法与数据处理层
主要负责：
图像尺寸变换；
Letterbox Padding；
AI2D 加速；
KPU 推理；
多尺度检测结果解析；
Anchor-based 后处理；
NMS；
BMP280 数据补偿。
业务逻辑层
主要负责：
污渍类别到优先级映射；
当前最高风险污渍判断；
污渍数量统计；
清洁建议输出；
共享状态维护。
应用与交互层
主要负责：
实时视频；
OSD 检测框；
状态栏；
环境参数；
OLED；
串口日志。
---
4. 硬件组成
4.1 当前代码涉及硬件
硬件	作用
RT-Thread Smart AI 套件 / CanMV K230	核心处理与 AI 推理
Camera	光伏板图像采集
LCD / IDE Display	实时视频与 OSD 显示
BMP280	温度、气压采集
I2C OLED	独立状态显示
TF / SD 存储	KModel 和配置文件存储
4.2 比赛完整原型附加硬件
硬件	作用
MG996R ×2	二自由度执行机构
U 型梁云台	实现俯仰 / 方位姿态调整
光敏元件	感知光源方向
自制电压差分 PCB	将多路光敏信号转换为方向偏差
光伏板 ×2	追光与污渍检测实验对象
---
5. 软件环境与主要依赖
当前主程序主要使用：
```python
import os
import ujson
import aicube
import time
import math
import _thread
import gc

from machine import FPIOA, I2C
from libs.PipeLine import ScopedTiming
from libs.Utils import *
from media.sensor import *
from media.display import *
from media.media import *

import nncase_runtime as nn
import ulab.numpy as np
import image
```
主要技术栈：
模块	用途
CanMV IDE K230	开发、调试与部署
MicroPython	主应用逻辑
`nncase_runtime`	KModel / KPU 运行时
KPU	神经网络硬件推理
AI2D	图像预处理硬件加速
`aicube`	检测模型后处理
`ulab.numpy`	轻量数组处理
`media.sensor`	摄像头
`media.display`	LCD / HDMI 显示
`media.media`	媒体资源管理
`_thread`	OLED 并行刷新
`gc`	MicroPython 内存回收
---
6. 摄像头双通道设计
当前程序没有让“显示”和“AI 推理”共用完全相同的图像格式，而是使用两条图像链路。
```mermaid
flowchart LR
    C[Camera] --> V[CHN0]
    C --> A[CHN2]

    V --> Y[YUV420]
    Y --> D[Display Video Layer]

    A --> R[RGB888 Planar 1280×720]
    R --> P[AI2D]
    P --> K[KPU]
    K --> N[NMS / Post Process]
    N --> O[OSD]
```
当前配置中：
```python
sensor.set_framesize(width=DISPLAY_WIDTH, height=DISPLAY_HEIGHT)
sensor.set_pixformat(PIXEL_FORMAT_YUV_SEMIPLANAR_420)

sensor.set_framesize(
    width=OUT_RGB888P_WIDTH,
    height=OUT_RGB888P_HEIGH,
    chn=CAM_CHN_ID_2
)
sensor.set_pixformat(
    PIXEL_FORMAT_RGB_888_PLANAR,
    chn=CAM_CHN_ID_2
)
```
这样设计的原因
显示模块更适合直接消费视频格式；AI 模型则需要 RGB Planar Tensor。
将两条链路分开可以减少主循环中的重复格式转换，使显示与推理逻辑更加清晰。
---
7. AI2D 图像预处理
7.1 为什么需要保持宽高比
如果直接将原始图像强制拉伸到模型输入尺寸，会导致目标几何比例改变，从而影响检测效果。
因此代码使用类似 Letterbox 的处理方式：
设原始图像尺寸为：
```text
Win × Hin
```
模型输入尺寸为：
```text
Wout × Hout
```
缩放比例：
```text
ratio_w = Wout / Win
ratio_h = Hout / Hin
ratio   = min(ratio_w, ratio_h)
```
新尺寸：
```text
Wnew = ratio × Win
Hnew = ratio × Hin
```
剩余区域在四周 Padding。
对应程序：
```python
def two_side_pad_param(input_size, output_size):
    ratio_w = output_size[0] / input_size[0]
    ratio_h = output_size[1] / input_size[1]
    ratio = min(ratio_w, ratio_h)

    new_w = int(ratio * input_size[0])
    new_h = int(ratio * input_size[1])

    dw = (output_size[0] - new_w) / 2
    dh = (output_size[1] - new_h) / 2

    top = int(round(dh - 0.1))
    bottom = int(round(dh + 0.1))
    left = int(round(dw - 0.1))
    right = int(round(dw - 0.1))

    return top, bottom, left, right, ratio
```
AI2D Padding 使用灰色 114：
```python
ai2d.set_pad_param(
    True,
    [0, 0, 0, 0, top, bottom, left, right],
    0,
    [114, 114, 114]
)
```
Resize 使用：
```python
ai2d.set_resize_param(
    True,
    nn.interp_method.tf_bilinear,
    nn.interp_mode.half_pixel
)
```
---
8. KPU 模型推理
模型路径由配置文件提供：
```python
kmodel_name = deploy_conf["kmodel_path"]
```
加载 KModel：
```python
kpu = nn.kpu()
kpu.load_kmodel(root_path + kmodel_name)
```
输入 Tensor：
```python
kpu.set_input_tensor(0, ai2d_output_tensor)
kpu.run()
```
读取输出：
```python
results = []
for i in range(kpu.outputs_size()):
    out_data = kpu.get_output_tensor(i)
    result = out_data.to_numpy().flatten()
    del out_data
    results.append(result)
```
当前代码预期模型具有 3 个尺度输出，并通过：
```python
aicube.anchorbasedet_post_process(...)
```
完成 Anchor-based 检测后处理。
使用步长：
```python
strides = [8, 16, 32]
```
说明当前部署逻辑与典型三尺度 Anchor 检测头结构匹配。
---
9. 后处理与 NMS
后处理输入包括：
三尺度输出 Tensor；
模型输入尺寸；
原始推理帧尺寸；
strides；
类别数；
confidence threshold；
NMS threshold；
anchors；
NMS option。
代码：
```python
det_boxes = aicube.anchorbasedet_post_process(
    results[0], results[1], results[2],
    kmodel_frame_size,
    frame_size,
    strides,
    num_classes,
    confidence_threshold,
    nms_threshold,
    anchors,
    nms_option
)
```
后处理之后，每个目标包含类别、置信度和目标框坐标，随后进入业务层进行风险评估。
---
10. 清洁优先级决策逻辑
当前策略不是简单地取“置信度最高的框”，而是按照污渍类型预设风险等级。
核心逻辑：
```python
def get_priority_info(det_boxes, labels):
    priority_counts = {1: 0, 2: 0, 3: 0, 4: 0}
    highest_priority = 5
    highest_priority_stain = "无污渍"

    for box in det_boxes:
        stain_type = labels[box[0]]
        priority = STAIN_PRIORITY.get(stain_type, 4)

        if priority < highest_priority:
            highest_priority = priority
            highest_priority_stain = stain_type

        if priority in priority_counts:
            priority_counts[priority] += 1

    return highest_priority, highest_priority_stain, priority_counts
```
例如当前帧检测到：
```text
Paper × 2
Branch × 1
Leaves × 1
```
即使 `Paper` 数量更多，系统仍然会输出：
```text
最高优先级：Leaves
等级：2
建议：尽快清理，避免堆积
```
这是一个简单的规则引擎。
它的优点是：
易解释；
易修改；
适合比赛原型快速实现；
不需要额外训练决策模型。
缺点则是当前规则还没有考虑：
污渍面积；
污渍位置；
污渍总覆盖率；
检测置信度；
光伏板有效发电区域；
污渍持续时间；
实际输出功率下降比例。
这些也是后续优化重点之一。
---
11. 多线程与共享数据
系统使用：
```python
shared_data = {
    'pressure': None,
    'temperature': None,
    'frame_count': 0,
    'highest_priority': 5,
    'highest_stain': "无污渍",
    'system_status': "运行中"
}
```
在 AI 主循环和 OLED 线程之间共享状态。
为了避免两个线程同时修改数据，使用：
```python
shared_lock = _thread.allocate_lock()
```
更新时：
```python
with shared_lock:
    shared_data['pressure'] = pressure
    shared_data['temperature'] = temperature
```
OLED 读取时同样加锁。
虽然这是一个比较简单的生产者 / 消费者结构，但已经体现了嵌入式多任务程序中共享资源同步的基本思想。
---
12. BMP280 驱动与容错
12.1 初始化流程
BMP280 默认地址：
```python
BMP280_ADDR = 0x76
```
初始化时先扫描总线：
```python
devices = i2c.scan()
```
如果未发现设备，则将：
```python
bmp280_present = False
```
避免后续直接访问不存在的外设。
12.2 校准参数读取
程序读取：
```text
0x88 ~ 0x9F
```
共 24 Byte 校准数据，并解析：
```text
digT1 ~ digT3
digP1 ~ digP9
```
随后通过补偿公式得到温度和气压。
12.3 错误恢复
当前设置：
```python
MAX_ERROR_COUNT = 10
```
I2C 通信异常时：
```python
error_count += 1
```
达到阈值后：
```python
bmp280_init()
```
重新初始化传感器。
这比“一次读取失败就退出程序”更适合长时间运行的嵌入式系统。
---
13. OLED 驱动设计
OLED 通过：
```python
FPIOA()
```
配置：
```python
fpioa.set_function(44, FPIOA.IIC3_SCL)
fpioa.set_function(45, FPIOA.IIC3_SDA)
```
创建：
```python
i2c = I2C(3, freq=400_000)
```
即当前代码中：
功能	配置
I2C 控制器	I2C3
SCL	Pin 44
SDA	Pin 45
OLED 地址	`0x3C`
BMP280 地址	`0x76`
总线频率	400 kHz
OLED 与 BMP280 共用同一条 I2C 总线，通过不同从机地址进行区分。
---
14. 显示系统
当前支持两种显示模式：
```python
display_mode = "lcd"
```
LCD：
```python
DISPLAY_WIDTH = ALIGN_UP(800, 16)
DISPLAY_HEIGHT = 480
```
HDMI：
```python
DISPLAY_WIDTH = ALIGN_UP(1920, 16)
DISPLAY_HEIGHT = 1080
```
初始化：
```python
if display_mode == "lcd":
    Display.init(Display.ST7701, to_ide=True)
else:
    Display.init(Display.LT9611, to_ide=True)
```
这种方式可以通过一个配置变量在不同显示设备之间切换。
---
15. 内存与资源管理
端侧 AI 设备的内存远小于 PC，因此内存管理是实际调试中比较重要的一部分。
当前代码使用几种方式降低长期运行风险。
15.1 Tensor 预分配
AI2D 输出 Tensor 在进入主循环前分配：
```python
data = np.ones(
    (1, 3, kmodel_frame_size[1], kmodel_frame_size[0]),
    dtype=np.uint8
)
ai2d_output_tensor = nn.from_numpy(data)
```
避免每一帧重复创建同一个输出 Buffer。
15.2 KPU 输出及时释放
```python
out_data = kpu.get_output_tensor(i)
result = out_data.to_numpy().flatten()
del out_data
```
15.3 周期垃圾回收
```python
if current_frame % 100 == 0:
    gc.collect()
```
15.4 结束时释放媒体资源
```python
sensor.stop()
Display.deinit()
MediaManager.deinit()
del ai2d_output_tensor
gc.collect()
nn.shrink_memory_pool()
```
---
16. 主程序运行时序
```mermaid
sequenceDiagram
    participant Main as Main Thread
    participant OLED as OLED Thread
    participant BMP as BMP280
    participant CAM as Camera
    participant AI2D as AI2D
    participant KPU as KPU
    participant OSD as Display/OSD

    Main->>OLED: start_new_thread()
    OLED->>OLED: 初始化 I2C / OLED
    Main->>BMP: bmp280_init()
    Main->>Main: 读取 deploy_config.json
    Main->>KPU: load_kmodel()
    Main->>AI2D: build()
    Main->>CAM: Sensor init / run

    loop 每一帧
        Main->>CAM: snapshot(CHN2)
        Main->>AI2D: resize + pad
        AI2D-->>Main: input tensor
        Main->>KPU: run()
        KPU-->>Main: multi-scale outputs
        Main->>Main: NMS + priority analysis
        Main->>OSD: draw UI / boxes

        opt 到达 BMP280 采样周期
            Main->>BMP: read_bmp280()
            BMP-->>Main: temperature / pressure
        end

        OLED->>Main: read shared_data with lock
        OLED->>OLED: refresh display
    end
```
---
17. 配置文件
默认路径：
```text
/sdcard/mp_deployment_source/deploy_config.json
```
模型路径同样位于：
```text
/sdcard/mp_deployment_source/
```
代码读取的字段包括：
```json
{
  "kmodel_path": "stain_detection.kmodel",
  "categories": [
    "Droppings",
    "Leaves",
    "Branch",
    "Paper"
  ],
  "confidence_threshold": 0.5,
  "nms_threshold": 0.2,
  "img_size": [320, 240],
  "num_classes": 4,
  "nms_option": false,
  "model_type": "AnchorBaseDet",
  "anchors": [
    [],
    [],
    []
  ]
}
```
> 上面的数值仅作为结构示意。实际运行时，请以模型训练 / 转换后生成的 `deploy_config.json` 为准，特别是 `img_size`、`anchors`、`num_classes`、`categories` 和模型文件名必须一致。
---
18. 建议的工程目录结构
当前程序通过固定路径读取模型，因此建议整理为：
```text
project/
├── README.md
├── src/
│   └── main.py
├── model/
│   ├── stain_detection.kmodel
│   └── deploy_config.json
├── hardware/
│   ├── schematic/
│   ├── pcb/
│   └── mechanical/
├── docs/
│   ├── embedded_competition_report.pdf
│   ├── system_architecture.png
│   └── demo_images/
└── dataset/
    └── README.md
```
开发板 SD 卡部署建议：
```text
/sdcard/
└── mp_deployment_source/
    ├── deploy_config.json
    └── stain_detection.kmodel
```
---
19. 部署与运行
19.1 开发环境
建议先完成：
K230 固件烧录；
CanMV IDE K230 安装；
USB 连接开发板；
摄像头单独测试；
LCD / IDE 图像显示测试；
I2C 扫描测试；
再运行完整程序。
官方开发文档：
```text
https://www.kendryte.com/k230_canmv/dev/zh/
```
19.2 模型部署
将：
```text
*.kmodel
deploy_config.json
```
放置到：
```text
/sdcard/mp_deployment_source/
```
19.3 硬件检查
确认：
```text
OLED  : 0x3C
BMP280: 0x76
I2C   : I2C3
SCL   : Pin 44
SDA   : Pin 45
```
19.4 正常启动日志示例
```text
启动OLED线程...
OLED初始化成功
BMP280初始化状态: 成功
进入主循环...
```
检测过程中可能输出：
```text
==================================================
检测到污渍数量: 3
最高优先级污渍: Leaves (等级2)
污渍分布统计:
  等级2: Leaves - 1个
  等级3: Branch - 1个
  等级4: Paper - 1个
清洁建议: 尽快清理，避免堆积
```
---
20. 比赛阶段性能结果
为了避免不同章节中的实验数据口径混淆，这里以比赛报告“主要性能指标”表中的保守值为主：
指标	比赛阶段结果
污渍检测精度	≥ 90%
污渍识别类别	4 类
清洁优先级	5 级
追光静态精度	±1°
追光动态误差	< ±2°（5°/s）
污渍覆盖率 30% 时协同误差	< 5%
系统响应时间	≤ 1 s
设计工作温度范围	-20℃ ~ 60℃
> 报告摘要和正文部分存在少量不同口径，例如摘要出现过 `93.5%` 识别准确率、部分描述出现过 `<3%` 协同误差。为了让公开 README 更稳妥，这里统一采用性能指标表中的 `≥90%` 和 `<5%`。后续如果重新做标准化实验，应直接给出测试集、样本数、mAP、Precision、Recall、FPS、测试条件等完整指标。
---
21. 当前项目的技术亮点
21.1 端侧 AI 推理
污渍检测不依赖云端服务器，模型直接在 K230 KPU 上执行。
优势：
延迟低；
不依赖网络；
数据无需持续上传；
适合边缘部署。
21.2 AI2D 硬件预处理
Resize 与 Padding 不完全依赖 CPU 执行，减少了主处理器的图像预处理负担。
21.3 双图像通道
显示链路和 AI 链路分离，可以分别使用 YUV 与 RGB Planar 格式。
21.4 AI 识别结果进一步转化为业务决策
模型不是只输出类别，而是继续经过：
```text
类别
 ↓
优先级
 ↓
统计
 ↓
清洁建议
```
形成了简单的“感知—判断—建议”闭环。
21.5 多线程 OLED
OLED 刷新与 AI 主线程分开，并通过 Lock 保护共享状态。
21.6 传感器容错
BMP280 具备：
设备扫描；
异常捕获；
错误计数；
自动重新初始化；
最后有效值保存。
21.7 软件 + PCB + 机械结构联合实现
完整比赛原型不仅包含 AI 代码，也完成了：
电压差分 PCB；
机械云台；
双舵机；
光伏板安装；
现场联调。
这也是本项目作为第一次嵌入式比赛实践最重要的收获之一。
---
22. 当前不足与未来优化方向
下面把“目前存在的问题”和“下一步怎么改”放在一起，不只写功能愿望，而是尽可能给出具体技术路线。
---
22.1 AI 数据集与检测模型优化
当前问题
当前类别只有：
```text
Droppings
Leaves
Branch
Paper
```
真实光伏环境中还存在：
灰尘；
泥点；
积雪；
水渍；
沙尘；
鸟类停留；
杂草遮挡；
裂纹；
热斑等问题。
同时，比赛阶段主要使用“检测准确率”描述结果，缺少完整目标检测评估指标。
优化方向
建立标准数据集划分：
```text
train / validation / test
```
建议至少记录：
```text
Precision
Recall
F1-score
mAP@0.5
mAP@0.5:0.95
Confusion Matrix
FPS
单帧推理延迟
模型大小
KPU 内存占用
```
进一步进行：
类别均衡；
Mosaic；
MixUp；
Random Brightness；
Random Contrast；
Shadow Augmentation；
Motion Blur；
雨雪天气增强；
小目标增强。
模型侧可以对比：
```text
当前 Anchor-based 模型
        ↓
更轻量模型 / 更高效检测头
        ↓
INT8 量化
        ↓
K230 实测 FPS / mAP / 内存
```
最终不应该只追求精度，而应该在：
```text
精度 × 延迟 × 内存 × 功耗
```
之间寻找端侧部署最优点。
---
22.2 从“类别优先级”升级为“风险评分”
当前问题
现在：
```text
Droppings = 1
Leaves    = 2
Branch    = 3
Paper     = 4
```
只要画面里出现一个高优先级类别，就直接取该类别作为最高风险。
这种策略简单，但不够精细。
例如：
一个面积很小的鸟粪；
一大片覆盖关键区域的树叶；
实际对发电量的影响不一定能仅靠固定类别等级判断。
优化方向
可以建立综合风险评分：
```text
Risk = α × ClassRisk
     + β × Coverage
     + γ × PositionWeight
     + δ × Confidence
     + ε × Duration
```
其中：
`ClassRisk`：污渍类别风险；
`Coverage`：检测框或分割区域覆盖比例；
`PositionWeight`：是否位于关键发电区域；
`Confidence`：模型置信度；
`Duration`：连续存在时间。
进一步可以结合光伏输出功率：
```text
PowerLoss = P_expected - P_actual
```
让清洁优先级真正和“发电损失”挂钩。
---
22.3 从目标检测升级为实例分割 / 语义分割
当前问题
Bounding Box 只能给出矩形区域，无法准确表示污渍真实覆盖面积。
优化方向
如果后续重点研究“污渍覆盖率”，建议尝试：
```text
Object Detection
      ↓
Instance Segmentation
      ↓
Pixel-level Coverage
```
直接计算：
```text
污渍像素数量 / 光伏板有效区域像素数量
```
这样比检测框面积更接近真实遮挡比例。
---
22.4 增加光伏板 ROI 定位
当前问题
当前代码默认整个摄像头画面都参与检测。
如果画面边缘包含桌面、墙体、天空、支架等背景，会增加误检风险。
优化方向
先做光伏板区域定位：
```text
Camera Frame
    ↓
Panel Detection / Perspective Transform
    ↓
PV Panel ROI
    ↓
Stain Detection
```
甚至可以通过四角标定做透视矫正，将不同角度拍摄的光伏板统一变换到标准平面后再检测。
---
22.5 追光控制升级为真正闭环控制
当前问题
比赛原型主要通过光敏电压差判断方向，再驱动 MG996R 调整角度。
这种方法容易受：
云层；
瞬时阴影；
环境反射光；
传感器差异；
舵机机械间隙；
抖动；
风载荷
影响。
优化方向 1：增加死区
```text
|error| < threshold
        ↓
      不动作
```
避免光照微小波动导致舵机不断抖动。
优化方向 2：PID
使用：
```text
error = left_light - right_light
```
以及：
```text
u(t) = Kp·e(t) + Ki∫e(t)dt + Kd·de(t)/dt
```
控制舵机调整量。
增加：
Integral Clamp；
Anti-windup；
输出限幅；
舵机角速度限制。
优化方向 3：编码器反馈
后续可增加 AS5600 等磁编码器获取真实角度：
```text
目标角度
   ↓
控制器
   ↓
MG996R
   ↓
机械云台
   ↓
AS5600
   └────────反馈────────┘
```
将目前近似的“开环 / 半闭环”方向控制升级为角度闭环。
优化方向 4：太阳位置模型 + 光敏修正
根据：
日期；
时间；
经度；
纬度；
计算理论太阳方位角与高度角，然后使用光敏阵列只做小范围误差修正：
```text
太阳位置算法 → 粗定位
光敏差分     → 精调
编码器       → 角度反馈
```
这比完全依赖光敏元件更加稳定。
---
22.6 环境传感器升级
当前问题
当前 BMP280 只有：
```text
温度
气压
```
这些参数对光伏运维有参考意义，但还不足以解释实际发电状态。
优化方向
增加：
传感器	用途
BME280 / SHT31	温湿度
辐照度传感器	太阳辐照强度
风速传感器	判断云台安全姿态
雨滴传感器	判断降雨 / 自动清洁策略
INA219 / INA226	光伏输出电压、电流、功率
光照传感器	辅助追光
最终可以建立：
```text
光照强度
    +
光伏输出功率
    +
污渍覆盖率
    +
板面角度
    ↓
发电效率估计
```
---
22.7 采集真实发电功率，验证系统是否真的提高效率
这是未来最重要的优化方向之一。
当前问题
目前更多是在验证：
```text
能不能追光
能不能识别污渍
```
但还没有真正建立：
```text
算法效果 → 发电量提升
```
之间的完整实验关系。
建议实验
设置：
```text
A 组：固定角度光伏板
B 组：智能追光光伏板
```
同时采集：
```text
Voltage
Current
Power
Irradiance
Temperature
Panel Angle
Time
```
计算：
```text
Energy = ∫ P(t) dt
```
比较全天累计发电量。
污渍实验也可以设置：
```text
Clean Panel
10% Coverage
20% Coverage
30% Coverage
```
记录输出功率变化，建立“遮挡率—发电损失”曲线。
这样项目会从“功能展示型作品”进一步变成“有定量实验支撑的工程系统”。
---
22.8 软件架构模块化
当前问题
当前很多功能集中在一个主程序文件中：
```text
OLED
BMP280
AI
UI
状态管理
资源管理
```
随着功能增加，单文件会越来越难维护。
优化方向
建议拆分：
```text
src/
├── main.py
├── config.py
├── ai/
│   ├── detector.py
│   ├── preprocess.py
│   └── postprocess.py
├── drivers/
│   ├── bmp280.py
│   └── oled.py
├── services/
│   ├── stain_service.py
│   └── telemetry.py
├── ui/
│   └── osd.py
└── utils/
    ├── logger.py
    └── memory.py
```
并将：
```text
硬件驱动
算法
业务逻辑
UI
```
彻底解耦。
---
22.9 从共享字典升级为消息 / 事件机制
当前问题
现在 OLED 和主线程通过 `shared_data + lock` 通信。
对于当前规模完全够用，但功能继续增加后会出现：
多个线程同时访问；
状态字段越来越多；
锁粒度不好控制；
调试困难。
优化方向
引入：
```text
Event
Queue
Message Bus
```
例如：
```text
AI Thread ── StainEvent ──► Decision Task
Sensor    ── SensorData ──► Telemetry Task
Decision  ── UIState ─────► Display Task
```
更加接近工程化 RTOS 软件结构。
---
22.10 Watchdog 与故障状态机
当前问题
目前已经有异常捕获和传感器重新初始化，但还缺乏系统级故障管理。
优化方向
建立状态机：
```text
INIT
 ↓
RUNNING
 ↓
DEGRADED
 ↓
RECOVERING
 ↓
ERROR
```
针对：
Camera failure；
KPU exception；
BMP280 offline；
OLED offline；
SD card error；
model load error；
memory low；
分别记录故障码。
同时增加硬件 Watchdog，避免程序完全卡死后无法自动恢复。
---
22.11 性能 Profiling
当前已经使用：
```python
ScopedTiming("total", debug_mode > 0)
```
后续可以把主循环继续细分：
```text
Camera Capture
AI2D
KPU Inference
Post Process
OSD Draw
Display
Sensor Read
```
分别统计：
```text
平均耗时
最大耗时
P95 延迟
FPS
```
找出真正瓶颈，而不是只凭感觉优化。
---
22.12 减少主循环动态内存分配
当前问题
虽然已经预分配 AI2D 输出 Tensor，但循环中仍然存在：
```python
results = []
result = out_data.to_numpy().flatten()
```
等动态对象创建。
优化方向
尽量复用 Buffer；
避免频繁 `flatten()` 创建副本；
复用统计数组；
降低字符串格式化频率；
减少每帧控制台大量 `print()`；
Release 模式关闭详细 timing/log。
对 MicroPython 设备而言，这些优化有助于降低 GC 抖动。
---
22.13 UI 性能优化
当前每帧会：
```python
osd_img.clear()
```
并重新绘制全部元素。
后续可以：
固定背景元素缓存；
只有状态变化时重绘文本；
降低传感器 UI 刷新频率；
将 AI 检测帧率与显示帧率解耦；
限制最大检测框数量。
例如：
```text
Camera Display: 30 FPS
AI Inference  : 10~15 FPS
Sensor Update : 1 Hz
OLED Update   : 1 Hz
```
不需要所有模块都以同样频率运行。
---
22.14 增加数据记录
后续建议记录：
```text
Timestamp
Temperature
Pressure
Irradiance
Panel Angle
Detected Class
Confidence
Coverage
Priority
PV Voltage
PV Current
PV Power
```
保存为：
```text
CSV / SQLite / Binary Log
```
这样才能做长期统计和算法复盘。
---
22.15 Wi-Fi / MQTT / 云端监控
后续可以形成：
```text
K230
 ↓
Wi-Fi / 4G
 ↓
MQTT
 ↓
Server
 ↓
Web Dashboard
```
Web 端显示：
实时截图；
当前污渍；
清洁优先级；
温度 / 气压；
光伏输出功率；
云台角度；
历史告警；
清洁记录。
---
22.16 自动清洁机构
当前系统停留在：
```text
检测 → 建议人工清洁
```
后续可以加入：
```text
检测
 ↓
风险判断
 ↓
自动清洁任务
 ↓
清洁机构
 ↓
再次检测
 ↓
确认是否清洁成功
```
清洁机构可考虑：
小型滚刷；
导轨刮板；
风吹；
喷淋；
干式清洁机构。
需要特别考虑：
水资源；
清洁功耗；
板面损伤；
夜间清洁策略；
防卡死；
限位保护。
---
22.17 电气与机械可靠性
当前比赛原型距离户外长期运行还有较大差距。
后续如果向工程化发展，需要考虑：
电气
反接保护；
过压 / 过流保护；
舵机独立供电；
电源滤波；
TVS；
ESD；
EMI / EMC；
防雷浪涌。
机械
防水；
防尘；
防锈；
风载荷；
云台自锁；
机械限位；
线缆拖拽；
舵机齿轮间隙；
长时间疲劳。
---
22.18 建立统一测试规范
后续每次优化都应该在同样条件下测试，而不是只看“演示效果”。
建议建立测试表：
```text
Test ID
Firmware Version
Model Version
Dataset Version
Lighting Condition
Temperature
Camera Distance
Object Size
Inference Time
Detection Result
Power Consumption
```
这样才能比较不同版本到底有没有提升。
---
23. 建议的版本路线图
V0.1 — 当前比赛原型
[x] K230 摄像头采集
[x] AI2D 预处理
[x] KPU 推理
[x] 4 类污渍检测
[x] Anchor-based 后处理
[x] 污渍优先级
[x] 清洁建议
[x] OSD
[x] BMP280 温度 / 气压
[x] OLED
[x] BMP280 异常恢复
[x] 内存回收
[x] 比赛原型光敏追光硬件
[x] 双 MG996R 二自由度云台
V0.2 — 软件工程化
[ ] 驱动模块拆分
[ ] AI 模块拆分
[ ] Logger
[ ] 系统状态机
[ ] Watchdog
[ ] FPS / latency profiler
[ ] 统一配置管理
[ ] SD 卡数据日志
V0.3 — 算法升级
[ ] 扩充数据集
[ ] 灰尘 / 积雪检测
[ ] mAP 标准评估
[ ] 光伏板 ROI
[ ] 分割模型
[ ] 覆盖率计算
[ ] 综合 Risk Score
V0.4 — 追光闭环
[ ] PID
[ ] 死区控制
[ ] 舵机软限位
[ ] AS5600 编码器
[ ] 太阳位置算法
[ ] 光敏精调
V0.5 — 发电效率验证
[ ] 电压采集
[ ] 电流采集
[ ] 功率计算
[ ] 辐照度采集
[ ] 固定板 vs 追光板对照实验
[ ] 污渍覆盖率 vs 功率损失实验
V1.0 — 智能光伏运维节点
[ ] Wi-Fi / 4G
[ ] MQTT
[ ] Web Dashboard
[ ] 历史数据库
[ ] 远程告警
[ ] 自动清洁机构
[ ] 长期稳定性测试
---
24. 常见问题排查
24.1 OLED 无显示
检查：
```text
VCC / GND
SCL / SDA
I2C Address = 0x3C
Pin44 / Pin45 映射
```
使用：
```python
print(i2c.scan())
```
确认设备是否出现。
---
24.2 BMP280 找不到
确认：
```text
地址是否为 0x76
模块是否实际使用 0x77
供电是否正确
I2C 是否被其他外设拉死
```
如果实际模块是 `0x77`，需要修改：
```python
BMP280_ADDR = 0x77
```
---
24.3 模型加载失败
检查：
```text
/sdcard/mp_deployment_source/
```
中是否存在：
```text
*.kmodel
deploy_config.json
```
并确认：
```json
"kmodel_path"
```
和实际模型文件名一致。
---
24.4 检测结果完全错误
重点检查：
`categories` 顺序是否与训练一致；
`num_classes`；
`anchors`；
`img_size`；
`strides`；
模型导出版本；
RGB / BGR 顺序；
Letterbox 预处理是否与训练一致。
---
24.5 检测框位置偏移
检查：
模型后处理是否已经反算 Padding；
原始推理尺寸是否正确；
`DISPLAY_WIDTH / OUT_RGB888P_WIDTH` 比例；
`DISPLAY_HEIGHT / OUT_RGB888P_HEIGH` 比例；
当前代码额外加入的 `status_bar_height` 是否与视频实际显示坐标一致。
这是后续非常值得重点核对的一点。
---
24.6 内存不足
尝试：
关闭 debug timing；
减少每帧 `print()`；
减少临时 list / numpy 对象；
降低输入分辨率；
复用 Tensor；
定期 `gc.collect()`；
检查 KPU output 是否及时释放。
---
24.7 AI FPS 偏低
逐段测量：
```text
Camera
AI2D
KPU
Postprocess
OSD
Display
```
不要直接认为瓶颈一定在模型。
有时真正耗时较多的是：
后处理；
字符绘制；
控制台输出；
图像格式转换。
---
25. 项目心得
作为大二学生第一次参加嵌入式比赛，这个项目最大的收获并不是单独学会某一个 API，而是第一次真正理解：
一个能够工作的嵌入式系统不是“把代码写出来”就结束了。
实际开发中需要同时面对：
```text
模型精度
模型格式
内存
实时性
摄像头
I2C
传感器
显示
PCB
机械结构
电源
线程同步
异常恢复
现场环境
```
很多问题在 PC 上不会出现，但到了开发板上会变成非常具体的问题，例如：
Tensor 占用过大；
摄像头格式不一致；
I2C 偶发通信失败；
OLED 与传感器共用总线；
UI 绘制影响帧率；
舵机动作导致供电波动；
模型能运行但检测框坐标不正确；
程序能运行几分钟，但长时间后出现内存问题。
整个过程经历了：
```text
需求分析
  ↓
方案选择
  ↓
资料学习
  ↓
模型训练
  ↓
模型部署
  ↓
驱动编写
  ↓
PCB / 机械搭建
  ↓
软硬件联调
  ↓
故障排查
  ↓
性能优化
  ↓
比赛展示
```
目前项目仍然只是一个工程原型，还有很多地方不够成熟。但也正因为是第一次参赛作品，所以希望保留这些实现细节和不足，而不是只展示最终效果。
后续如果继续完善，希望真正把项目从：
```text
“能识别、能追光”
```
推进到：
```text
“能够量化证明提升发电效率，并能够长期稳定运行”
```
这会是项目下一阶段最重要的目标。
---
26. 致谢
感谢：
RT-Thread 社区；
CanMV / K230 相关开发资料；
比赛指导老师；
团队成员；
在硬件、算法和调试过程中提供资料与帮助的开发者社区。
本项目主要用于学习、比赛与技术交流。
如果你同样是第一次接触：
```text
K230
CanMV
RT-Thread Smart
Edge AI
目标检测
传感器
PCB
嵌入式系统
```
希望这个项目能够提供一些可参考的思路。
---
27. License
本项目当前主要用于学习、比赛和技术交流。
若用于二次开发或公开发布，请同时确认：
所使用训练数据集的许可证；
模型结构与预训练权重许可证；
CanMV / RT-Thread / 第三方库许可证；
相关硬件参考设计的授权要求。
---
Project Status
```text
Status : Prototype / Competition Project
Stage  : Undergraduate Year 2
Author : Sophomore Student
Contest: First Embedded Systems Competition Experience
```
