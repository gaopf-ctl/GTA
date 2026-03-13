# -*- coding: utf-8 -*-
import numpy as np
import pandas as pd
import geopandas as gpd
from multiprocessing import get_context, cpu_count
from shapely.strtree import STRtree

def _init_worker(road_geoms, dist_m):
    global TREE, DIST_M_G
    TREE = STRtree(road_geoms)
    DIST_M_G = dist_m

def _worker_chunk(task):
    start, sub_pts = task
    pairs = TREE.query(sub_pts, predicate="dwithin", distance=DIST_M_G)
    hit = np.zeros(len(sub_pts), dtype=bool)
    if pairs.size:
        hit[pairs[0]] = True
    return start + np.flatnonzero(hit)

if __name__ == "__main__":
    # =========================================================
    # 0 路径参数
    # =========================================================
    gps_path = r"F:\gpf\24年12月份1周的重货数据\货运202412\按能源类型拆分2\gps_20241215_diesel.pkl"
    link_path = r"F:\gpf\路网匹配\上海市路网\opt_link.shp"
    target_crs = "EPSG:32650"
    dist_m = 200
    n_proc = min(50, cpu_count())
    # =========================================================
    # 1 读取GPS数据（pkl）并确保 geometry
    # =========================================================
    df = pd.read_pickle(gps_path)
    if not isinstance(df, gpd.GeoDataFrame) or ("geometry" not in df.columns):
        if {"lng", "lat"}.issubset(df.columns):
            df = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df["lng"], df["lat"]), crs="EPSG:4326")
        elif {"经度", "纬度"}.issubset(df.columns):
            df = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df["经度"], df["纬度"]), crs="EPSG:4326")
        else:
            raise ValueError("GPS数据缺少坐标列（lng/lat 或 经度/纬度），无法构建 geometry")
    # =========================================================
    # 2 读取路网（只需要 link）
    # =========================================================
    link = gpd.read_file(link_path, columns=["geometry"])
    # =========================================================
    # 3 坐标统一到 EPSG:32650（米单位）
    # =========================================================
    link = link.to_crs(target_crs)
    df = df.to_crs(target_crs)
    # =========================================================
    # 4 多进程 STRtree(dwithin 200m) 标注路上点
    # =========================================================
    valid_mask = df.geometry.notna() & ~df.geometry.is_empty
    valid_idx = df.index[valid_mask].to_numpy()
    pt_geoms_valid = df.loc[valid_mask, "geometry"].to_numpy()
    road_geoms = link.geometry[link.geometry.notna() & ~link.geometry.is_empty].to_numpy()

    # Windows 下 spawn 会序列化 initargs。不要把全部点几何传给每个 worker，
    # 改成固定块任务，避免 Pool 初始化阶段长时间卡住。
    chunk_points = 100_000
    tasks = [
        (start, pt_geoms_valid[start:start + chunk_points])
        for start in range(0, len(pt_geoms_valid), chunk_points)
    ]
    chunksize = 1
    print(f"valid_points={len(pt_geoms_valid):,}, road_geoms={len(road_geoms):,}")
    print(f"n_proc={n_proc}, task_count={len(tasks)}, chunk_points={chunk_points}")
    print("开始多进程")
    with get_context("spawn").Pool(
        processes=n_proc,
        initializer=_init_worker,
        initargs=(road_geoms, dist_m),
    ) as pool:
        print("pool._processes =", pool._processes)
        hit_pos_parts = pool.map(_worker_chunk, tasks, chunksize=chunksize)
    hit_pos_parts = [x for x in hit_pos_parts if x.size]
    hit_pos = np.concatenate(hit_pos_parts) if hit_pos_parts else np.array([], dtype=np.int64)
    on_road = np.zeros(len(df), dtype=bool)
    on_road[valid_idx[hit_pos]] = True
    df["point_type"] = np.where(on_road, "路上点", "路侧点")
    # =========================================================
    # 5 列名标准化 + 仅保留路上点
    # =========================================================
    rename_map = {"车牌": "agent_id", "经度": "lng", "纬度": "lat", "GPS时间": "time"}
    rename_map = {k: v for k, v in rename_map.items() if k in df.columns}
    df_1 = df.rename(columns=rename_map).loc[on_road].reset_index(drop=True)
    df_1.to_pickle(r"C:\Users\pc\Desktop\gpf\货运走廊与社区人群暴露公平性论文\df\df_7.pkl")
    print(f"已识别路上点: {on_road.sum()} / {len(df)}")
    print(f"df_1 行数: {len(df_1)}")
