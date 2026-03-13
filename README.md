# GTA

## 路上轨迹点提取脚本说明

脚本文件：`路上轨迹点提取.py`

该脚本用于从重货 GPS 轨迹点中识别“路上点”，并输出筛选后的数据集（`df_1.pkl`）。

## 依赖环境

- Python 3.x
- numpy
- pandas
- geopandas
- shapely

## 输入数据

脚本内当前使用的是硬编码路径（可按需要修改）：

- `gps_path`：GPS 轨迹 `pkl` 文件  
  示例：`F:\gpf\24年12月份1周的重货数据\货运202412\按能源类型拆分2\gps_20241209_diesel.pkl`
- `link_path`：路网 `shp` 文件（只读取 `geometry`）  
  示例：`F:\gpf\路网匹配\上海市路网\opt_link.shp`

GPS 数据要求：

- 若已有 `geometry` 列，可直接使用；
- 若无 `geometry`，需包含以下之一用于构造点：
  - `lng` + `lat`
  - `经度` + `纬度`

## 处理流程

1. 读取 GPS `pkl` 和路网 `shp`。
2. 统一坐标系到 `EPSG:32650`（米单位）。
3. 过滤空几何点和空路网几何。
4. 基于 `STRtree.query(..., predicate="dwithin", distance=dist_m)` 判断点到路网距离。
5. 采用多进程分块计算（`spawn` + chunk）识别命中点。
6. 生成 `point_type` 字段：
   - 命中：`路上点`
   - 未命中：`路侧点`
7. 列名标准化并仅保留路上点导出。

## 关键参数（脚本内可修改）

- `target_crs = "EPSG:32650"`
- `dist_m = 200`：判定“路上点”的距离阈值（米）
- `n_proc = min(40, cpu_count())`：进程数
- `chunk_points = 100000`：每个任务块点数

## 输出结果

- 中间结果字段：`point_type`（`路上点` / `路侧点`）
- 最终输出：`df_1.pkl`（仅保留路上点）
  - 当前路径：`C:\Users\pc\Desktop\gpf\论文——货运走廊与社区人群暴露公平性\df\df_1.pkl`

## 列名标准化规则

脚本会将以下中文列名映射为英文：

- `车牌 -> agent_id`
- `经度 -> lng`
- `纬度 -> lat`
- `GPS时间 -> time`

## 运行方式

在项目目录执行：

```bash
python 路上轨迹点提取.py
```

运行后会输出有效点数、任务数、进程数及识别结果统计信息。
