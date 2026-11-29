# build.spec - PyInstaller 빌드 설정
# 실행: pyinstaller build.spec

from pathlib import Path
import sys

_SPEC_DIR = Path(SPECPATH) if "SPECPATH" in globals() else Path.cwd()
sys.path.insert(0, str(_SPEC_DIR))
sys.path.insert(0, str(_SPEC_DIR / "src"))  # 앱 모듈(B안)

from app_info import APP_DISPLAY_NAME, APP_VERSION
from build_app import (
    UNUSED_MODULE_EXCLUDES, make_windows_version_info, ministry_fighter_data, without_openssl,
    without_unused_datas, without_unused_qt,
)

block_cipher = None

dist_name = f"{APP_DISPLAY_NAME}_{APP_VERSION}"
version_info = make_windows_version_info()

# 화면 글자 따기(걷어낼 수 있는 선택형 미니앱): 폴더가 있을 때만 모델·onnxruntime을 넣는다(numpy는 아래 _NUMPY).
# html은 폴더와 무관하게 넣는다. src/ui_text.py(v4.5)와 screen_text/layout.py가 html.escape를 쓴다.
# 걷어낸 빌드에서 html을 빼면 빌드는 성공하고 EXE만 시작하지 못했다(2026-10-31 실측).
_SCREEN_TEXT = (_SPEC_DIR / "screen_text").is_dir()
_SCREEN_TEXT_DATAS = [
    ('screen_text/models', 'screen_text/models'),
    ('screen_text/icon.svg', 'screen_text'),
    ('screen_text/licenses', 'screen_text/licenses'),
] if _SCREEN_TEXT else []
_SCREEN_TEXT_IMPORTS = ['onnxruntime'] if _SCREEN_TEXT else []

# 개인정보 가림(걷어낼 수 있는 선택형 미니앱): 폴더가 있을 때만 모델·아이콘·고지를 넣는다. 글자 따기 엔진을 빌려 쓰므로
# 글자 따기가 없으면 가림도 뺀다. 코드는 optional_mini_apps의 등록 줄과 main.py의 worker 갈래를 따라 들어온다.
_REDACTION = _SCREEN_TEXT and (_SPEC_DIR / "redaction").is_dir()
_REDACTION_DATAS = [
    ('redaction/models', 'redaction/models'),
    ('redaction/icon.svg', 'redaction'),
    ('redaction/licenses', 'redaction/licenses'),
] if _REDACTION else []

# 정부대전 2026(걷어낼 수 있는 선택형 미니게임): 폴더가 있을 때만 게임 자료·글꼴·아이콘·고지를 넣는다.
# 게임 자료는 저장소 폴더를 그대로 넣지 않고 EXE용으로 묶은 사본을 넣는다(PNG → 무손실 WebP, 새 그림이 대신하는 옛
# 도트 그림 제외. build_app.ministry_fighter_data, 화면은 한 화소도 같다).
# 그림이 모두 WebP라 PySide6 훅이 모으는 Qt의 WebP 읽기 플러그인이 EXE에 있어야 한다(release 묶음 검사가 본다).
_MINISTRY_FIGHTER = (_SPEC_DIR / "ministry_fighter").is_dir()
_MINISTRY_FIGHTER_DATAS = [
    (ministry_fighter_data(_SPEC_DIR), 'ministry_fighter/data'),
    ('ministry_fighter/fonts', 'ministry_fighter/fonts'),
    ('ministry_fighter/icon.png', 'ministry_fighter'),
    ('ministry_fighter/licenses', 'ministry_fighter/licenses'),
] if _MINISTRY_FIGHTER else []
# numpy는 글자 따기(모델 입력)와 정부대전 음악 합성(ministry_fighter/synth)이 쓴다. 둘 다 걷어내면 뺀다(음악 설계 3절).
_NUMPY = _SCREEN_TEXT or _MINISTRY_FIGHTER

a = Analysis(
    ['main.py'],
    pathex=[str(_SPEC_DIR), str(_SPEC_DIR / "src")],
    binaries=[],
    datas=[
        ('icon', 'icon'),
        ('fonts', 'fonts'),
        ('resources', 'resources'),
        ('licenses', 'licenses'),
        ('LICENSE', '.'),
    ] + _SCREEN_TEXT_DATAS + _REDACTION_DATAS + _MINISTRY_FIGHTER_DATAS,
    hiddenimports=[
        'PySide6.QtCore',
        'PySide6.QtGui',
        'PySide6.QtWidgets',
        'PySide6.QtSvg',
        'PySide6.QtSvgWidgets',
        'PySide6.QtXml',
        'PySide6.QtNetwork',
        'qfluentwidgets',
        'cryptography',
        'cryptography.fernet',
        'cryptography.hazmat.primitives.kdf.pbkdf2',
        'cryptography.hazmat.primitives.hashes',
        'cryptography.hazmat.backends',
        'cryptography.hazmat.backends.openssl',
        'pythoncom',
        'win32job',
        'win32api',
        'xml.etree.ElementTree',
        'defusedxml',
        'defusedxml.ElementTree',
    ] + _SCREEN_TEXT_IMPORTS + (['numpy'] if _NUMPY else []),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # 불필요한 모듈 제외 (경량화)
        'matplotlib',
        'pandas',
        'PIL',
        'scipy',
        'tkinter',
        'wx',
        'PyQt5',
        'PyQt6',
        'xmlrpc',
        'unittest',
        'pydoc',
        'doctest',
        'asyncio',
        # 'concurrent'는 빼지 않는다: 글자 따기 엔진이 concurrent.futures의 스레드 실행기를 쓴다(2026-11-09 속도 개선)
        'multiprocessing',
        'ctypes.test',
        'lib2to3',
        'distutils',
        'pkg_resources',
        'setuptools',
        'IPython',
        'jupyter',
        'notebook',
        'pytest',
        'sphinx',
        'sqlalchemy',
        'arrow',
        'pendulum',
        'loguru',
        # 배포 EXE에는 Python용 OpenSSL이 없다(2026-11-10 검사 지적 조치). _ssl·_hashlib가 libssl·libcrypto를
        # 끌고 들어온다. 새 버전 확인은 winhttp_get(WinHTTP), hashlib.sha256은 내장 구현이 같은 값을 낸다.
        # 앱 코드에서 ssl, hashlib.pbkdf2_hmac·scrypt·new를 쓰면 EXE에서만 깨진다(test_packaging.py가 막는다).
        'ssl',
        '_ssl',
        '_hashlib',
        # PySide6 불필요 서브모듈 제외 (대폭 경량화)
        # 주의: QtXml, QtSvg, QtSvgWidgets, QtNetwork는 qfluentwidgets가 사용하므로 제외 금지
        'PySide6.QtQml',
        'PySide6.QtQuick',
        'PySide6.QtQuickWidgets',
        'PySide6.QtWebEngine',
        'PySide6.QtWebEngineCore',
        'PySide6.QtWebEngineWidgets',
        'PySide6.QtWebChannel',
        'PySide6.Qt3DCore',
        'PySide6.Qt3DRender',
        'PySide6.Qt3DInput',
        'PySide6.Qt3DLogic',
        'PySide6.Qt3DExtras',
        'PySide6.Qt3DAnimation',
        'PySide6.QtMultimedia',
        'PySide6.QtMultimediaWidgets',
        'PySide6.QtBluetooth',
        'PySide6.QtNfc',
        'PySide6.QtPositioning',
        'PySide6.QtLocation',
        'PySide6.QtSensors',
        'PySide6.QtSerialPort',
        'PySide6.QtSql',
        'PySide6.QtTest',
        'PySide6.QtCharts',
        'PySide6.QtDataVisualization',
        'PySide6.QtOpenGL',
        'PySide6.QtOpenGLWidgets',
        'PySide6.QtPdf',
        'PySide6.QtPdfWidgets',
        'PySide6.QtRemoteObjects',
        'PySide6.QtScxml',
        'PySide6.QtStateMachine',
        'PySide6.QtDesigner',
        'PySide6.QtHelp',
        'PySide6.QtUiTools',
        'PySide6.QtConcurrent',
        'PySide6.QtDBus',
        'PySide6.QtHttpServer',
        # 앱이 부르지 않는 모듈(2026-11-29 용량 전수 조사, 목록과 근거는 build_app.UNUSED_MODULE_EXCLUDES)
    ] + list(UNUSED_MODULE_EXCLUDES) + ([] if _NUMPY else ['numpy']),
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# ONNX Runtime 1.30.0의 Python CPU 엔진은 pybind11 확장을 쓴다. 훅이 함께 수집한 독립 DLL만 뺀다.
a.binaries = [
    entry for entry in without_unused_qt(without_openssl(a.binaries))
    if entry[0].replace("\\", "/").lower() != "onnxruntime/capi/onnxruntime.dll"
]
# 실행 중 읽지 않는 icon/ 사본과 한·영 밖의 Qt 번역을 뺀다(2026-11-29 용량 전수 조사, build_app.without_unused_datas).
a.datas = without_unused_datas(a.datas)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name=dist_name,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,          # UPX 압축으로 크기 최소화
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,     # 콘솔 창 숨김 (GUI 앱)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon/icon_fixed_256.ico',
    version=version_info,
)
