# 棲心聖境 3D 建模腳本

全寺沿用以國清寺導覽圖為參考的五軸佈局。山門位於東南側，門洞朝東。彌勒殿、雨花殿、大雄寶殿、藥師殿及觀音殿依山遞高，保留各殿略微錯位與轉角。

前山可從溪上的石拱橋走向山門，穿過掛有四個原書法字、由左至右讀作「棲心聖境」的門洞，再沿放生池側徑前往殿前石階。兩側配置竹叢、亭和塔。殿宇採灰瓦、金色正脊與細短金色翹脊，翹脊末端略微上挑。斗拱收在簷下並接入承托木樑，山門兩側的灰瓦壓頂沿牆身連續鋪設。

## 運行

已用 Blender 4.5 後台模式匯出。腳本使用 Blender 內建模組，匾額取自 `maps/plaque.png`。

```bash
blender --background --python tools/build-temple.py
```

## 產出

PNG 預覽均為 1920 × 1080。

| 檔案 | 說明 |
| --- | --- |
| [temple.blend](../out_temple/temple.blend) | 可編輯工程，含匾額素材 |
| [temple.glb](../out_temple/temple.glb) | 含材質及匾額貼圖的單一 3D 檔 |
| [render_aerial.png](../out_temple/render_aerial.png) | 全寺鳥瞰 |
| [render_gate.png](../out_temple/render_gate.png) | 山門與門前石階 |
| [render_forecourt.png](../out_temple/render_forecourt.png) | 山門外至豐干橋的寫實材質樣段 |
| [render_main_hall.png](../out_temple/render_main_hall.png) | 大雄寶殿斜前方取景，暫隱前景雨花殿以展示重檐、立面與殿前石階 |

## 山門至石橋材質樣段

沿用實際 3D 石階與橋面，給石材、舊木和灰瓦加上較低對比的漫反射貼圖與較淡的石材、瓦面法線。貼圖由腳本從固定種子生成，打包進 Blender 與 GLB，溪岸岩石保留立體輪廓。山門外有平整石鋪前場、卵石路帶、風化赭牆與灰石牆腳。網頁點「山門石橋」可旋轉看細節。

溪橋後、山門內、池畔、前殿轉折和後山設置平坦石臺，各段以短石階銜接。大雄寶殿石階下方為延伸至兩側的平坦廣場。香爐位於正門中線，步行路線從爐旁通過。香爐以深青褐色爐腹、暖銅色口沿和偏綠銅鏽表現青銅。點香前維持空爐。

## 古樹與植被

- 上層院落成對配置水杉，殿前兩側配置金黃銀杏，山門內側配置展冠古松，山門外側再配置一對水杉。
- 七處紅圈依院落和道路對應到 3D 地形，山門外側增補一個對植位置，共八棵古樹。各株都有樹幹、根、分枝和立體冠葉。
- 以參考圖的暖赭牆、灰瓦、青綠、金赭與暖橙的混合秋林調色。灰瓦脊線、林葉與岩石的細節仍待精修。
- `app/landscape.html` 已接入此模型供遊覽與石徑步行驗收。大雄寶殿前有空爐和香灰面，三炷香由遊覽頁點選後加入。手機離線整合請見 `offline/` 的既有版本。

## 建模參考

- [Blender Environment Kits](https://github.com/EL4CTEO/blender-skills/blob/main/skills/blender-environment-kits/SKILL.md)
- [Scenario Blender Hard Surface](https://github.com/scenario-labs/skills/blob/main/skills/dcc/blender/scenario-blender-hard-surface/SKILL.md)
