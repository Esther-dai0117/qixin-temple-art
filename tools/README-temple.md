# 國風寺院 3D 建模腳本

> 用途：按「中軸對稱」構圖（參考 `maps/guofeng-aerial-aligned-gate.png`）程序化生成
> 棲心聖境寺院建築群的真 3D 模型，走 **Blender 建模 → 導出 GLB → Three.js 加載** 的管線。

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

## 場景構成（中軸對稱，對稱軸 X=0，由南向北依山遞高）

1. **地形**：起伏山勢（北高南低、中軸緩坡、隨機微起伏），依山遞高。
2. **山門**：南端歇山門樓。
3. **放生池**：山門正北，圓形水面 + 石欄。
4. **鐘樓 / 鼓樓**：放生池兩側對稱，重檐亭式。
5. **大雄寶殿**：中軸核心，重檐歇山頂 + 轉角斗拱 + 正面五柱。
6. **後方殿宇**：兩座對稱配殿（西/東）+ 中軸藏經閣，層層遞高。

## 國風構件實現

- **歇山頂** `xieshan_roof`：正脊 + 四坡 + 四角飛檐上翹（`eave_up` 控制翹角）。
- **斗拱** `dougong`：坐斗 + 十字交疊拱 + 小升，佈於屋簷下轉角。
- **配色**：深灰瓦 `#4a4a52`、金色正脊 `#c9a34a`、朱紅柱 `#b23a2e`、
  黃牆 `#e0c878`、白石台基 `#cfc8ba`、碧池水 `#4a8f86`。

## 下一步（導出 GLB 後）

把 `temple.glb` 放入倉庫 `characters/` 或新增 `assets/3d/`，在 `app/index.html` 用
`GLTFLoader` 加載，替換/疊加現有的四季平面貼圖地面，完成 #13 地圖真 3D 化。
