# Solar-stain detection

#### 介绍
基于RT-Thread  Smart AI套件的太阳能电池板污渍检测系统，专门设计用于CanMV IDE平台。系统能够实时检测太阳能电池板上的各种污渍类型（目前能实现鸟类排泄物、落叶、树枝、纸张四种污渍的检测），并智能评估清洁优先级，为维护团队提供最优清洁策略。同时，系统提供实时可视化界面，显示检测结果、清洁建议和污渍统计信息。

#### 软件架构
# 软件架构说明

## 整体架构
本系统采用分层模块化设计，基于RT-Thread Smart AI套件和CanMV IDE平台构建。系统架构分为四层，各层职责明确，通过标准化接口通信：

```
+-----------------------+
|     用户交互层         |  # 实时可视化与结果展示
+-----------------------+
|     业务逻辑层         |  # 污渍分析与决策引擎
+-----------------------+
|   AI推理与处理层       |  # 模型执行与数据处理
+-----------------------+
| 硬件抽象与驱动层       |  # 硬件资源统一管理
+-----------------------+
```

## 分层架构详解

### 1. 硬件抽象与驱动层
- **摄像头管理模块**：
  - 双通道并行处理架构（显示通道+AI处理通道）
  - 支持分辨率动态配置（800×480/1920×1080）
  - 自动格式转换（YUV420↔RGB888）
  
- **显示管理模块**：
  - 多显示模式支持（LCD/HDMI）
  - 分层渲染架构：
    - 底层：摄像头原始视频流
    - OSD层：检测结果叠加
  - 分辨率自适应渲染

- **资源管理模块**：
  - 统一硬件资源分配接口
  - 生命周期管理（初始化和释放）
  - 异常处理与资源回收

### 2. AI推理与处理层
- **图像预处理引擎**：
  - 基于AI2D的硬件加速处理
  - 智能宽高比保持算法：
    ```python
    def two_side_pad_param(input_size, output_size):
        ratio_w = output_size[0] / input_size[0]
        ratio_h = output_size[1] / input_size[1]
        ratio = min(ratio_w, ratio_h)  # 保持宽高比
        new_w = int(ratio * input_size[0])
        new_h = int(ratio * input_size[1])
        dw = (output_size[0] - new_w) / 2
        dh = (output_size[1] - new_h) / 2
        # 计算四边填充像素...
        return top, bottom, left, right, ratio
    ```
  - 灰度填充优化（114值填充）

- **模型推理模块**：
  - KPU运行时管理
  - 多尺度输出处理（支持FPGA/ASIC加速）
  - 张量内存池管理

- **后处理模块**：
  - 锚点基础检测解码
  - 非极大值抑制（NMS）优化
  - 置信度阈值过滤

### 3. 业务逻辑层
- **污渍分析引擎**：
  - 优先级映射系统：
    ```python
    STAIN_PRIORITY = {
        "Droppings": 1,   # 最高优先级
        "Leaves": 2,      # 高优先级
        "Branch": 3,      # 中优先级
        "Paper": 4        # 低优先级
    }
    ```
  - 动态优先级评估算法
  - 污渍分布统计（按优先级分类计数）

- **清洁决策模块**：
  - 基于污渍特性的建议生成：
    ```python
    CLEANING_ADVICE = {
        "Droppings": "立即清洁！具有腐蚀性",
        "Leaves": "尽快清理，避免堆积",
        "Branch": "中等优先级，可安排清理",
        "Paper": "低优先级，最后处理"
    }
    ```
  - 实时决策更新机制

- **数据统计模块**：
  - 污渍数量实时统计
  - 历史数据分析接口（预留）

### 4. 用户交互层
- **可视化界面系统**：
  - 状态显示面板：
    - 实时清洁优先级
    - 动态清洁建议
  - 污渍统计面板：
    - 优先级分布图表
    - 各类污渍数量统计
  - 视觉标注系统：
    - 分级颜色编码（红→绿表示优先级）
    - 智能标签定位算法

- **控制台输出系统**：
  - 结构化检测日志
  - 性能监控数据输出
  - 系统状态实时报告

## 关键特性

### 1. 自适应处理流水线
```mermaid
graph LR
A[图像采集] --> B[格式转换]
B --> C[智能缩放]
C --> D[AI推理]
D --> E[结果分析]
E --> F[决策生成]
F --> G[可视化渲染]
```

### 2. 多级优先级管理系统
- **四级优先级架构**：
  1. 紧急（红色）：腐蚀性污渍
  2. 高（橙色）：易堆积污渍
  3. 中（黄色）：常规污渍
  4. 低（绿色）：无害污渍

- **动态评估算法**：
  - 实时识别最高优先级污渍
  - 污渍数量加权计算

### 3. 资源优化机制
- **内存管理**：
  - 张量预分配与复用
  - 主动垃圾回收（gc.collect）
  - 内存池压缩（nn.shrink_memory_pool）

- **计算优化**：
  - AI2D硬件加速
  - KPU并行计算
  - 异步处理流水线

### 4. 配置驱动架构
- **热加载配置系统**：
  ```json
  {
    "kmodel_path": "stain_detection.kmodel",
    "categories": ["Droppings", "Leaves", "Branch", "Paper"],
    "confidence_threshold": 0.5,
    "nms_threshold": 0.2,
    "img_size": [320, 240],
    "num_classes": 4,
    "model_type": "AnchorBaseDet"
  }
  ```
- **模块化组件**：
  - 可替换AI模型
  - 可扩展污渍类型
  - 可配置显示参数

## 扩展性设计
1. **多模型支持架构**：
   - 预留model_type接口
   - 兼容锚点/无锚点检测模型

2. **污渍类型扩展接口**：
   ```python
   # 添加新污渍类型示例
   STAIN_PRIORITY["Pollen"] = 2.5  # 中等优先级
   CLEANING_ADVICE["Pollen"] = "定期清洁，避免积累"
   ```

3. **显示适配器模式**：
   - 抽象显示接口
   - 支持第三方显示设备接入

4. **数据导出接口**：
   - JSON格式检测结果
   - 历史数据记录功能（预留）
   - 远程API对接（预留）


#### 安装教程

1.  xxxx
2.  xxxx
3.  xxxx

#### 使用说明

1.  xxxx
2.  xxxx
3.  xxxx

#### 参与贡献

1.  Fork 本仓库
2.  新建 Feat_xxx 分支
3.  提交代码
4.  新建 Pull Request


#### 特技

1.  使用 Readme\_XXX.md 来支持不同的语言，例如 Readme\_en.md, Readme\_zh.md
2.  Gitee 官方博客 [blog.gitee.com](https://blog.gitee.com)
3.  你可以 [https://gitee.com/explore](https://gitee.com/explore) 这个地址来了解 Gitee 上的优秀开源项目
4.  [GVP](https://gitee.com/gvp) 全称是 Gitee 最有价值开源项目，是综合评定出的优秀开源项目
5.  Gitee 官方提供的使用手册 [https://gitee.com/help](https://gitee.com/help)
6.  Gitee 封面人物是一档用来展示 Gitee 会员风采的栏目 [https://gitee.com/gitee-stars/](https://gitee.com/gitee-stars/)
