# 第三方组件与素材

源码通过依赖文件安装开发环境。便携包附带相应运行库，复用和再分发时请核对各组件原有的许可及声明。

- [Ren’Py](https://github.com/renpy/renpy) 8.5.2，游戏引擎、启动器、中文字体及相关依赖。便携版随附 `engine/LICENSE.txt`，游戏输出保留 `game/renpy_license.txt`。
- [CPython](https://github.com/python/cpython) 3.10 与引擎内的 3.12。编辑器侧的声明见便携包中的 `licenses/Python.txt`。
- [PySide6、Shiboken6 和 Qt](https://www.qt.io/qt-for-python) 用于桌面界面。编译版本与依赖清单一致，运行库位于 `_internal`。请保留动态库与第三方声明，发布时核对所用 Qt 模块及其许可。对应源码可从 [Qt 下载归档](https://download.qt.io/archive/qt/) 及 [Qt for Python](https://code.qt.io/cgit/pyside/pyside-setup.git/) 获取。
- [Pillow](https://github.com/python-pillow/Pillow) 用于程序化绘制控件，版权声明见便携包中的 `licenses/Pillow.txt`。
- [PyInstaller](https://github.com/pyinstaller/pyinstaller) 用于构建 Windows 便携版，许可见 `licenses/PyInstaller.txt`。

八张示例背景来自 RpyCraft 的模板素材。《留给明天的信》两名示例角色共用 illustrations/letter.png。另有四位原创人物共用 illustrations/cast.png。上述示例美术使用生成式绘图工具制作。示例背景、品牌图标、用户导入的字体和其他素材各自保留原有权利。请只发布有权分发的内容。
