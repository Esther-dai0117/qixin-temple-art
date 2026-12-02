# 國風寺院 3D 建模腳本

> 用途：按「國清寺真實佈局」程序化生成（五條南北縱軸、依山遞高、山門朝東、不對稱、
> 彼此不平行不垂直、自然散落，參考 `maps/guoqing-layout-reference.jpg`）棲心聖境寺院建築群的真 3D 模型，
> 走 **Blender 建模 → 導出 GLB → Three.js 加載** 的管線。

## 前置

- 任一裝有 **Blender 3.x / 4.x / 5.x** 的機器（免費開源，https://www.blender.org/download/ ）。
- 無需任何插件、MCP、外部 Python 包。腳本只用 Blender 內建 `bpy`。

## 運行

```bash
# 後台模式（推薦，無需開 GUI）
blender --background --python tools/build-temple.py

# 或簡寫
blender -b --python tools/build-temple.py
```

## 產出（寫到 `out_temple/`）

| 檔案 | 說明 |
| --- | --- |
| `temple.glb` | 單文件 GLB（含材質），供 `app/index.html` 的 GLTFLoader 加載 |
| `temple.blend` | 可繼續編輯的工程文件 |
| `render_front.png` | 正面效果圖 |
| `render_three_quarter.png` | 斜四十五度效果圖 |
| `render_aerial.png` | 鳥瞰效果圖 |

## 場景構成（國清寺五軸佈局，依山遞高、山門朝東、不對稱）

1. **地形**：起伏山勢（北高南低、中軸緩坡、確定性微起伏），依山遞高。
2. **山門**：東南入口，面朝東（旋轉 90°）。
3. **放生池**：中軸南段，圓形水面 + 石欄。
4. **鐘樓 / 鼓樓**：分列放生池兩側，略錯位不對稱，重檐亭式。
5. **中正主軸**（由南向北遞高）：放生池 → 彌勒殿 → 雨花殿 → 大雄寶殿（重檐歇山 + 斗拱 + 正面五柱）→ 藥師殿 → 觀音殿。
6. **西軸**：安養堂 → 三聖殿 → 羅漢堂 → 藏經閣（妙法堂）。
7. **東一軸**：聚賢堂 → 方丈樓 → 迎塔樓（塔）。
8. **東二軸**：里客堂 → 大徹堂 → 修竹軒。

所有建築落腳高度由 `terrain_height(x, y)` 依地形取樣，底座不埋地。
每座建築在五軸基準坐標上加小幅偏移（dx/dy）並繞 Z 軸微旋轉（±3°~±7°），
彼此不嚴格平行、不嚴格對齊，呈現依山就勢的自然散落感（中軸主殿保持正立作視覺錨點）。

## 國風構件實現

- **歇山頂** `xieshan_roof`：正脊 + 四坡 + 四角飛檐上翹（`eave_up` 控制翹角）。
- **斗拱** `dougong`：坐斗 + 十字交疊拱 + 小升，佈於屋簷下轉角。
- **配色**：深灰瓦 `#4a4a52`、金色正脊 `#c9a34a`、朱紅柱 `#b23a2e`、
  黃牆 `#e0c878`、白石台基 `#cfc8ba`、碧池水 `#4a8f86`。

## 下一步（導出 GLB 後）

把 `temple.glb` 放入倉庫 `characters/` 或新增 `assets/3d/`，在 `app/index.html` 用
`GLTFLoader` 加載，替換/疊加現有的四季平面貼圖地面，完成 #13 地圖真 3D 化。
