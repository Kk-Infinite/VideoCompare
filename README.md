# VideoCompare · Windows

English | [简体中文](#简体中文)

Compare up to nine images and videos in an adjustable grid. Two panes can also be compared with a draggable wipe. Videos share a timeline, and still images stay in place during playback.

[Download for Windows x64](../../releases/latest)

## VideoCompare in action

### Inspect a color grade with the wipe

Pull the divider across two versions of the same shot. In this example, lifted shadows reveal more detail over the lake and around Chicago’s street grid. The frame timestamps below the canvas show which frame each clip is displaying.

![VideoCompare in English showing a draggable wipe between two grades of a nighttime Chicago clip](docs/screenshots/wipe-comparison.jpg)

### Keep a detail in view with anchor keyframes

Set keyframes along a shot and zoom in on the area you want to inspect. Here, four keyframes keep a section of the Himalayan ridgeline centered while comparing a warm and a cool grade.

![Side-by-side mountain clips with a green anchor, four timeline keyframes, and the anchor controls](docs/screenshots/anchor-keyframes.jpg)

### Review video, stills, and animation together

This four-pane grid combines two still images, a video, and an animated WebP. Scrub one timeline to inspect the moving sources alongside the references.

![Four-pane English preview with a reef photograph, a Chicago video, a mountain photograph, and an aurora animation](docs/screenshots/mixed-media-grid.jpg)

Demo clips were made from still imagery. [Image credits](docs/screenshots/credits.md)

## Download and run

Download `VideoCompare-win-x64.zip` from [Releases](../../releases), extract the entire folder, then double-click `VideoCompare.exe`.

Drop up to nine files onto the app to load them into panes A through I. You can also create a desktop shortcut pointing to `VideoCompare.exe` and drop files onto it to launch the app and load them automatically. Common image formats include PNG, JPEG, BMP, WebP, and TIFF. GIF, APNG, and animated WebP play on the shared timeline with their original frame delays.

## Controls

| Action | How to use it |
|---|---|
| Adjust the layout | Choose the pane count and number of columns. Use **Wipe** for a two-pane comparison. Reducing the pane count hides the extra files until you restore it |
| Manage files and sound | Click a pane’s letter to expand its controls. The close button clears only that pane. Each pane starts muted. **Clear files** unloads all files and keeps the originals on disk |
| Clean preview | Hide on-canvas controls, file information, the wipe handle and line, and anchor markers while keeping the toolbar accessible |
| Independent zoom and pan | Use a pane’s lock button to move and zoom it independently. Lock it again to restore the shared framing immediately |
| Play and seek | Press Space or right-click the canvas to play or pause. Click or drag the timeline to seek at source resolution. Playback resumes on release if it was playing before the drag |
| Step through frames | Use Left and Right for the previous and next frame, or Home and End for the first and last frame in the shared interval. Frame stepping uses the first visible video as its reference |
| Inspect the view | Scroll to zoom, drag to pan, and press R to reset. Double-click a pane to toggle between a solo view and the comparison layout |
| Show media details | Use **File info** to toggle the resolution, format or frame rate, duration where applicable, and file size |
| Inspect with filters | Choose grayscale, invert, high contrast, lift shadows, luma zones, or edge detection. The same filter applies to all visible panes |
| Change appearance | The app starts in dark mode. Use the theme button to switch to light mode. The language picker supports Simplified Chinese, Traditional Chinese, English, Russian, French, Korean, and Japanese |

Playback loops by default. Each video is sampled by its frame timestamps. The shortest visible video determines the shared interval. With animations only, the longest animation determines the interval and shorter animations repeat within it.

## View anchors

Select **Add anchor** and click a point in a pane. While the anchor is active, it keeps that point centered in the selected pane, or at the canvas center in wipe mode. Use the wheel to zoom around the anchor. To add or edit a keyframe, seek to a time and drag the marker. Right-click while holding the left button to cancel the drag. Use `[` and `]` to jump between keyframes.

Enable **Shift all keys** to move the entire anchor track by the same offset at any time. Pausing or deleting the anchor preserves the current framing. Press R to reset the view.

## Export video

Select **Export** to render the current comparison or a single video. Comparison exports retain the layout, zoom, anchor track, and filter. Single-video exports use the original framing and apply the current filter. Choose an available audio track or export silently. MP4 and MOV support H.264 and H.265, while AVI supports H.264.

## Run from source and build

Extract the Windows x64 embeddable Python 3.10.11 into `python-3.10.11-embed-amd64` in the project root. Install pip in that environment and enable `import site` in `python310._pth`. Run these commands from the project root in PowerShell:

```powershell
& .\python-3.10.11-embed-amd64\python.exe -m pip --isolated install --only-binary=:all: -r .\requirements.txt
& .\python-3.10.11-embed-amd64\python.exe .\main.py
```

Run `& .\packaging\build.ps1` to build the Windows x64 portable version in `dist\VideoCompare`. Distribute the entire folder. Use `-Output` to build into a new directory.

---

## 简体中文

图片与视频对比是一个 Windows 桌面工具，支持最多九路混合对比。

## 下载与启动

在仓库的 [Releases](../../releases) 下载 `VideoCompare-win-x64.zip`，解压整个目录后双击 `VideoCompare.exe`。

从源码运行时，将 Windows x64 便携 Python 3.10.11 解压到项目根目录的 `python-3.10.11-embed-amd64`。确认该环境已安装 pip，并在 `python310._pth` 中启用了 `import site`。在项目根目录用 PowerShell 安装依赖并启动：

```powershell
& .\python-3.10.11-embed-amd64\python.exe -m pip --isolated install --only-binary=:all: -r .\requirements.txt
& .\python-3.10.11-embed-amd64\python.exe .\main.py
```

应用使用工作区内的便携 Python。可一次拖入最多九个文件，按 A 到 I 排列。点击画面左上角的字母可展开各路的文件及音量控件。支持 PNG、JPEG、BMP、WebP、TIFF 等常见图片格式，GIF、APNG 和动态 WebP 按原帧间隔随共享时间轴播放。

便携版在解压后可为 `VideoCompare.exe` 创建桌面快捷方式。把图片或视频拖到这个快捷方式上，程序会启动并自动载入，最多九个文件。快捷方式的目标直接指向 EXE。

| 操作 | 用法 |
|---|---|
| 对比视图 | 支持二至九路网格，列数可手动指定。双路可切换到分割。减少窗口数量会隐藏多出来的素材，恢复窗口数量即可再次显示 |
| 左右互换 | 点击顶部的「互换」。文件和音量一起交换，左侧始终为 A，右侧始终为 B |
| 清空文件 | 点击顶部的「清空文件」，卸载所有素材，保留磁盘上的源文件 |
| 单路清除 | 展开画面左上角的字母按钮，点击关闭图标清除此路素材 |
| 纯净模式 | 隐藏预览上的控件、文件信息、分割线和锚点。在画布下方的工具栏可关闭 |
| 独立缩放和平移 | 展开对应窗口并点击锁图标解锁。再次锁定时立即恢复到共享构图 |
| 播放与定位 | 空格播放或暂停，点击或拖动时间轴定位。Home / End 或播放键两侧的跳转按钮可查看第一帧及共享区间内的最后一帧 |
| 循环播放 | 默认开启，到达对比终点时从头继续播放。点击「循环开」可关闭 |
| 声音 | 各路默认静音。展开对应画面的字母按钮后，可开启声音并单独调节音量 |
| 逐帧 | ← / → 查看上一帧或下一帧，以第一路可见视频的帧时间为准 |
| 鼠标操作 | 双击画面切换单路或恢复上一次对比布局，右键单击播放或暂停 |
| 观察细节 | 滚轮以鼠标为中心联动缩放，可缩小到适应画布大小的 0.1%。拖动画面平移，按 R 复位 |
| 文件信息 | 默认开启，在各路画面的左下角按素材类型显示信息。点击「文件信息」可隐藏或重新显示 |
| 视野锚定 | 点击「添加锚点」，用十字加绿圆光标在对应窗口选点，包括素材画面外的留白。落点后恢复普通光标。定位到其他时刻后，拖动绿圆可添加关键帧，在已有关键帧处拖动可调整位置 |
| 界面主题 | 默认暗色。点击右上角的太阳切换到亮色，点击月亮切回暗色 |
| 观察滤镜 | 从工具栏选择黑白亮度、反相、高对比度、暗部提升、亮度分区、边缘检测。所有可见画面使用相同滤镜 |
| 界面语言 | 顶部选择简体中文、繁體中文、English、Русский、Français、한국어 或 日本語。语言文件在 `locales` 中 |

拖动时间轴时按源分辨率取帧。若拖动前正在播放，松开后会继续播放。

视野锚定期间，两路会同步移动视野。并排时目标保持在所选画面中央，分割时保持在整个画布中央，拖分割线只改变两路的可见范围。从绿圆侧边可拖动与分割线重合的锚点。拖动锚点时画面实时移动，松开左键才写入关键帧。按住左键时再按右键可取消拖动，画面回到拖动前的位置。

锚定控件显示在所选画面的底部中央。「显示锚点」默认开启，绿圆始终显示。取消勾选后，鼠标靠近才显示。两种显示方式下都可以拖动绿圆。滚轮围绕锚点缩放，播放时按实际帧时间在线性插值后的坐标取景。时间轴上的绿色标记代表关键帧，按 `[` / `]` 可跳转到上一／下一关键帧。按 Esc 可取消添加或拖动，点击「暂停锚定」可恢复自由平移并保留关键帧。锚点跟随素材互换，在当前会话中有效。

勾选「锚点整段改变」后，锚点会红色闪烁。在任意时刻拖动会按同一偏移平移全部关键帧，保留关键帧的时间和数量。

## 导出视频

顶部的「导出」可选当前对比画面或指定一路视频。对比导出从区间起点开始，保留布局、缩放、锚定和滤镜。指定一路导出整段视频，使用源构图并应用当前滤镜。可选一条可用音轨，也可导出无声视频。MP4 和 MOV 支持 H.264、H.265，AVI 支持 H.264。导出可在进度窗口取消。

六种观察滤镜分别位于 `filters` 下的独立文件，`filters/__init__.py` 负责注册滤镜与转换图像格式。

各路以各自视频轨的起始时间归零，在同一时间轴上按帧时间戳选帧。最短的可见视频决定对比时长。只有动图时以最长动图为准，较短动图会在区间内重复播放。如源视频的开头内容本身错位，需先在素材侧对齐。

画面使用软件解码，界面显示 8 位 RGB，主要用于 SDR 画面对比。高分辨率和高帧率素材的实时播放表现取决于机器性能。

## 打包 Windows x64 便携版

```powershell
& .\packaging\build.ps1
```

默认输出位于 `dist\VideoCompare`。双击其中的 `VideoCompare.exe` 运行，分发时请压缩整个目录。重新打包可用 `-Output` 指定新目录。构建会裁掉未使用的 Qt Quick、QML、PDF 和虚拟键盘等组件。
