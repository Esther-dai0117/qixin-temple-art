# 祖师像出图说明（即梦 · 照片 → 工笔画）

祖堂墙上的祖师像，用你提供的照片做人物参考，在即梦里画成工笔重彩的挂像。程序已经留好位置：几张图就挂几幅（建议 1–6 幅）。没画好的位置先挂占位像，写着「恭請祖像」。

---

## 一、每一幅的规格

| 项目 | 要求 |
|---|---|
| 比例 | **竖幅 2:3**，例如 1024×1536。程序会自己加上裱边和天杆、地杆，图里**不要画边框和卷轴** |
| 构图 | 正面全身坐像，人物居中，头顶留约 1/10 空白，脚下画到脚踏 |
| 背景 | 素白或米色绢底，干净无景物（挂在黄幔前，背景越干净越好看） |
| 文字 | **不要任何文字、题款、印章**。AI 写的字一定会错。法号和生平由程序在点开后显示 |
| 文件 | 导出 jpg 或 webp，单张最好不超过 300 KB，文件名用拼音或编号，例如 `zushi-1.webp` |

---

## 二、即梦里的步骤

1. 选「图片生成」，上传祖师照片作为**参考图**，参考类型选「**人物形象**」（没有这一项就选「主体」），参考强度调到最高或接近最高。
2. 比例选 **2:3**。
3. 粘贴下面的提示词。文字里**只写风格和姿势，不要描述长相**，长相全部交给照片，免得工具「自由发挥」画得不像。
4. 一次出 4 张，挑脸最像、神情最安详的一张。脸不像就把参考强度再调高，或者换一张更清楚的正面照片。
5. 照片如果是黑白的，在提示词里写上袈裟颜色（见第三节「可替换部分」），工具就会上色。

---

## 三、提示词

### 中文（即梦用）

> 中国传统工笔重彩祖师像，高僧正面端坐于雕花紫檀太师椅上，双手自然放在膝上，一手持白玉如意，一手持念珠，身穿【赭黄色海青，外披朱红色金线田相袈裟】，椅背搭锦缎椅披，脚踏上放一双僧鞋，人物居中，神情慈和安详，细腻的墨色勾线，线条有粗细变化，矿物颜料质感（朱砂、石青、石绿、赭石、泥金），袈裟纹样精细，绢本设色，素白绢底，背景干净无景物，柔和平光，庄严肃穆，高细节，竖构图

**可替换部分**（【】里那句，照照片里祖师实际的穿着改）：
- 黄色海青、红色袈裟（最常见）：「赭黄色海青，外披朱红色金线田相袈裟」
- 褐色常服：「深褐色僧袍，外披赭红色袈裟」
- 灰色常服：「灰色僧袍，外披土黄色袈裟」
- 照片里手上没拿东西，就把「一手持白玉如意，一手持念珠」改成「双手结定印放在腹前」

### English（Midjourney 等用）

> Traditional Chinese gongbi heavy-color portrait of an eminent Buddhist master, seated frontally on a carved rosewood armchair, hands resting on knees, holding a white jade ruyi scepter and prayer beads, wearing [an ochre-yellow robe under a vermilion patchwork kasaya with gold trim], brocade chair cover, a pair of monk's shoes on the footstool, centered, serene and compassionate expression, fine ink outlines with varied line weight, mineral pigments (cinnabar, azurite, malachite, ochre, gold leaf), detailed kasaya pattern, painted on silk, plain off-white silk background, no scenery, soft even light, solemn, highly detailed, vertical composition

Midjourney 加：`--ar 2:3 --style raw --cref <照片链接> --cw 100`

### 反向提示词（Negative）

**中文**：文字，汉字，题款，印章，签名，水印，边框，卷轴，背景景物，现代服装，眼镜反光，照片质感，3D 渲染，塑料感，过饱和，畸形的手，多余手指，模糊，低清

**English**：text, chinese characters, inscription, seal, signature, watermark, frame, scroll, background scenery, modern clothing, glasses glare, photographic look, 3d render, plastic look, oversaturated, deformed hands, extra fingers, blurry, lowres

> 祖师照片里戴眼镜的，保留眼镜（参考你第一张照片最左边那幅），只是避免镜片反光。

---

## 四、画好以后

把下面这些发给我，我放进程序：

1. 画好的图（每位一张）
2. 挂的顺序（从左到右）
3. 每一位的**法号**、**称号**（例如「國清寺第 X 代方丈」「天台宗 X 祖」），**生卒年**和**一两句生平**都可以不填

程序里显示的字都是繁体，你发简体就行，我来转。

---

## 五、注意

- **照片的使用**：祖师照片如果来自寺院或别人拍摄，上线前最好征得寺院同意。
- **AI 生成标识**：和其他 AI 出图一样，即梦的「AI生成」标记不要自己抹掉；详见《美术风格指南》第八节。
- 出图记录（日期、工具、提示词）请保存好，以备查询。
