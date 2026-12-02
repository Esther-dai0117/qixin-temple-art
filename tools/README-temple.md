# 棲心聖境 3D 建模腳本

全寺沿用以國清寺導覽圖為參考的五軸佈局。山門位於東南側，門洞朝東。彌勒殿、雨花殿、大雄寶殿、藥師殿及觀音殿依山遞高，保留各殿略微錯位與轉角。

前山可從溪上的石拱橋走向山門，穿過掛有「棲心聖境」手寫匾額的門洞，再沿放生池側徑前往殿前石階。兩側配置竹叢、亭和塔。殿宇採灰瓦、金色正脊與細短金色翹脊，翹脊末端略微上挑。斗拱收在簷下並接入承托木樑，山門兩側的灰瓦壓頂沿牆身連續鋪設。

## 運行

已用 Blender 4.5 後台模式匯出。腳本使用 Blender 內建模組，匾額取自 `maps/plaque.png`。

```bash
blender --background --python tools/build-temple.py
```

## 產出

三張 PNG 預覽均為 1920 × 1080。

| 檔案 | 說明 |
| --- | --- |
| [temple.blend](../out_temple/temple.blend) | 可編輯工程，含匾額素材 |
| [temple.glb](../out_temple/temple.glb) | 含材質及匾額貼圖的單一 3D 檔 |
| [render_aerial.png](../out_temple/render_aerial.png) | 全寺鳥瞰 |
| [render_gate.png](../out_temple/render_gate.png) | 山門與門前石階 |
| [render_main_hall.png](../out_temple/render_main_hall.png) | 大雄寶殿斜前方取景，暫隱前景雨花殿以展示重檐、立面與殿前石階 |

此版供全寺佈局和建築幾何驗收。山林密度與材質仍為初稿，模型尚未接入手機離線入口。

## 建模參考

- [Blender Environment Kits](https://github.com/EL4CTEO/blender-skills/blob/main/skills/blender-environment-kits/SKILL.md)
- [Scenario Blender Hard Surface](https://github.com/scenario-labs/skills/blob/main/skills/dcc/blender/scenario-blender-hard-surface/SKILL.md)
