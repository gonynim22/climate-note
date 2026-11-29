# build_app.py - PyInstaller 빌드 자동화 스크립트
from pathlib import Path
import subprocess
import sys
import os

# 앱 모듈은 src/에 있다(B안). build.spec·verify가 import해도 app_info를 찾게 한다.
_SRC_DIR = Path(__file__).resolve().parent / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from app_info import APP_AUTHOR, APP_DISPLAY_NAME, APP_VERSION, app_exe_name

# 배포 EXE에 넣지 않는 OpenSSL 파일(2026-11-10 검사 지적 조치). 앞의 넷은 Python용 OpenSSL과 그것을 끌고
# 들어오는 확장 모듈이고, 다음은 Qt가 OpenSSL을 찾아 쓰는 연결 플러그인이다(안에 OpenSSL 버전 표시가 있다).
# 마지막 둘은 Git Bash에서 빌드하면 PATH의 mingw64 OpenSSL이 섞여 드는 이름이다(2026-09-28).
# 새 버전 확인은 winhttp_get(WinHTTP), 해시는 Python 내장 구현, 본문 암호화는 cryptography가 맡는다.
OPENSSL_FILE_NAMES = frozenset({
    "libcrypto-3.dll", "libssl-3.dll", "_ssl.pyd", "_hashlib.pyd", "qopensslbackend.dll",
    "libcrypto-3-x64.dll", "libssl-3-x64.dll",
})


def without_openssl(entries):
    """PyInstaller 묶음 목록(이름, 원본, 종류)에서 OPENSSL_FILE_NAMES의 파일만 뺀다. 순서는 유지한다.

    qopensslbackend.dll은 모듈이 아니라 PySide6 훅이 모으는 플러그인이라 build.spec의 excludes로는 빠지지 않는다.
    """
    return [entry for entry in entries
            if entry[0].replace("\\", "/").rsplit("/", 1)[-1].lower() not in OPENSSL_FILE_NAMES]


# ── 용량 줄이기(2026-11-29 전수 조사) ──────────────────────────────────────────────────────────────
# Claude와 Codex가 따로 조사해 둘 다 "빼도 기능·모양·성능이 같다"고 본 것(약 9.9MB)과, 판정이 갈렸지만 사용자가
# 빼기로 정한 opengl32sw.dll(7.7MB)을 뺀다. 근거와 남긴 것(그림 형식·TLS 플러그인 등)은
# docs/work/2026-11-29-size-audit-independent.md.

# Qt 가상 키보드 플러그인과 그것만 끌어오는 DLL(EXE 안 폴더 포함 이름, 소문자). PySide6 훅이 platforminputcontexts를
# 통째로 모으는데 앱은 Windows 기본 입력기를 쓰고 QT_IM_MODULE을 정하지 않는다. Qt6Quick·Qt6Qml 계열과 Qt6OpenGL은
# 이 플러그인 하나를 거쳐서만 들어온다(DLL 106개의 PE import 대조). 일반 창에서 올라오지 않는 것도 확인했다.
UNUSED_QT_BINARIES = frozenset({
    "pyside6/plugins/platforminputcontexts/qtvirtualkeyboardplugin.dll",
    "pyside6/qt6virtualkeyboard.dll",
    "pyside6/qt6quick.dll",
    "pyside6/qt6qml.dll",
    "pyside6/qt6qmlmodels.dll",
    "pyside6/qt6qmlmeta.dll",
    "pyside6/qt6qmlworkerscript.dll",
    "pyside6/qt6opengl.dll",
    # 소프트웨어 OpenGL(7.7MB): 앱이 OpenGL 화면을 청했는데 PC의 OpenGL이 부실할 때만 Qt가 찾는 예비 파일이다.
    # 앱은 OpenGL을 쓰지 않고(코드 0건, 창·게임 모두 일반 그리기), 끌어오는 DLL도 없다. 조사 때 Codex는 업무 PC 확인 뒤로
    # 미루자고 했고, 2026-11-29 사용자가 빼기로 정했다(틀려도 그 화면만 비고 데이터와 무관, 이전 EXE로 되돌릴 수 있다).
    "pyside6/opengl32sw.dll",
})

# 실행 중 읽는 앱 아이콘은 이것뿐이다(main.py의 트레이·창 아이콘). EXE 파일 아이콘은 build.spec의 icon=이 빌드 때
# icon_fixed_256.ico를 따로 박아 넣으므로 icon/ 폴더의 나머지 사본은 EXE 안에서 읽는 곳이 없다.
RUNTIME_ICON_FILES = frozenset({"icon/icon_fixed_32.ico"})

# Qt 번역(PySide6/translations)은 앱이 installTranslator를 부르지 않아 읽는 곳이 없다. 한국어·영어만 남긴다.
KEPT_QT_TRANSLATION_SUFFIXES = ("_ko.qm", "_en.qm")

# 앱이 부르지 않는 Python 모듈(build.spec의 excludes에 더한다). 앱 코드가 import하는 모듈은 여기에 넣지 않는다
# (tests/test_packaging.py가 점 붙은 이름과 np.<묶음> 속성 사용까지 대조한다).
UNUSED_MODULE_EXCLUDES = (
    # numpy가 처음 부를 때만 불러오는 하위 묶음. 앱·onnxruntime은 쓰지 않는다(import 뒤 sys.modules에 없음).
    # numpy.ma(np.median이 부른다)·numpy.linalg(numpy import 때 올라온다)는 빼지 않는다.
    "numpy.random", "numpy.fft", "numpy.f2py", "numpy.polynomial", "numpy.testing", "numpy.matlib",
    # Windows 이벤트 로그 기록기: logging.handlers.NTEventLogHandler만 연다. 앱은 RotatingFileHandler를 쓴다.
    "winerror", "win32evtlog", "win32evtlogutil",
    # 기록을 메일로 보내는 처리기(logging.handlers)와 urllib.request의 FTP 처리기가 그때 가서 불러오는 모듈.
    "smtplib", "ftplib",
    # sys.platform으로 갈려 Windows에서는 고르지 않는 구현.
    "qframelesswindow.linux", "qframelesswindow.mac",
    "qframelesswindow.utils.linux_utils", "qframelesswindow.utils.mac_utils",
    "darkdetect._linux_detect", "darkdetect._mac_detect",
    "ctypes._aix", "ctypes.macholib", "_aix_support",
    # 이미 뺀 PIL이 없어 지금도 import에 실패하는 묶음(qfluentwidgets가 ImportError를 받아 흐림 없이 그린다).
    "colorthief",
    # 대화형 sqlite3 창과 프로세스 실행기(multiprocessing은 이미 뺐다. 앱은 스레드 실행기만 쓴다).
    "sqlite3.__main__", "concurrent.futures.process",
)


def _bundle_name(entry) -> str:
    return entry[0].replace("\\", "/").lower()


def without_unused_qt(entries):
    """PyInstaller 묶음 목록(이름, 원본, 종류)에서 UNUSED_QT_BINARIES의 파일만 뺀다. 순서는 유지한다."""
    return [entry for entry in entries if _bundle_name(entry) not in UNUSED_QT_BINARIES]


def without_unused_datas(entries):
    """자료 목록에서 실행 중 읽지 않는 icon/ 사본과 한·영 밖의 Qt 번역만 뺀다. 순서는 유지한다."""
    kept = []
    for entry in entries:
        name = _bundle_name(entry)
        if name.startswith("icon/") and name not in RUNTIME_ICON_FILES:
            continue
        if name.startswith("pyside6/translations/") and not name.endswith(KEPT_QT_TRANSLATION_SUFFIXES):
            continue
        kept.append(entry)
    return kept


MINISTRY_FIGHTER_PACK = "build/ministry_fighter_data"   # 정부대전 게임 자료를 EXE용으로 묶은 폴더(저장소에 넣지 않는다)


def ministry_fighter_data(root) -> str:
    """정부대전 게임 자료를 EXE용으로 묶고 그 폴더를 돌려준다(build.spec이 datas에 넣는다).

    저장소의 `ministry_fighter/data`는 PNG 그대로 두고, EXE에는 무손실 WebP로 바꾸고 새 그림이 대신하는 옛 도트 그림을
    뺀 사본을 넣는다(2026-11-18 용량 줄이기, `tools/ministry_fighter_pack.py`). 바꾼 그림이 원본과 한 화소라도 다르면
    PackError로 빌드가 멈춘다.
    """
    from tools.ministry_fighter_pack import pack

    target = Path(root) / MINISTRY_FIGHTER_PACK
    report = pack(Path(root) / "ministry_fighter" / "data", target)
    print(f"정부대전 자료 묶음: 파일 {report['files']}개, 뺀 옛 도트 {len(report['skipped'])}장, "
          f"{report['bytes_before'] / 1e6:.2f}MB → {report['bytes_after'] / 1e6:.2f}MB")
    return str(target)


def _windows_version_parts(version: str) -> tuple[int, int, int, int]:
    """``v3.5``/``v3.6a`` 형식 앱 버전을 Windows 4-part 숫자 버전으로 변환한다.

    마지막 자리에 붙는 소문자 한 글자는 패치 표기이며 다음 자리 숫자로 옮긴다
    (``a``→1, ``b``→2 ...). ``v3.6``이 ``3.6.0.0``이므로 ``v3.6a``는
    ``3.6.1.0``이 되어 Windows 속성에서 두 산출물이 구분되고 버전도 증가한다.
    접미사를 그냥 버리면 두 파일이 같은 숫자 버전을 갖게 된다.
    """
    raw = version.strip().lstrip("vV")
    suffix = 0
    if raw and raw[-1].isalpha():
        letter = raw[-1].lower()
        if not ("a" <= letter <= "z"):
            raise ValueError(f"Windows 버전으로 변환할 수 없습니다: {version}")
        suffix = ord(letter) - ord("a") + 1
        raw = raw[:-1]

    raw_parts = raw.split(".")
    max_parts = 3 if suffix else 4
    if not 1 <= len(raw_parts) <= max_parts or any(
        not part.isdigit() for part in raw_parts
    ):
        raise ValueError(f"Windows 버전으로 변환할 수 없습니다: {version}")

    parts = tuple(int(part) for part in raw_parts)
    if suffix:
        # 접미사는 base 바로 다음 자리에 놓는다. major.minor 뒤면 세 번째 자리다.
        # v3.6a -> (3, 6, 1, 0),  v3.6.2a -> (3, 6, 2, 1)
        parts = parts + (0,) * max(0, 2 - len(parts)) + (suffix,)
    return parts + (0,) * (4 - len(parts))


def make_windows_version_info():
    """app_info를 단일 출처로 사용하는 PyInstaller Windows 버전 리소스."""
    from PyInstaller.utils.win32.versioninfo import (
        FixedFileInfo,
        StringFileInfo,
        StringStruct,
        StringTable,
        VarFileInfo,
        VarStruct,
        VSVersionInfo,
    )

    version_parts = _windows_version_parts(APP_VERSION)
    version_text = ".".join(str(part) for part in version_parts)
    return VSVersionInfo(
        ffi=FixedFileInfo(
            filevers=version_parts,
            prodvers=version_parts,
            mask=0x3F,
            flags=0x0,
            OS=0x40004,
            fileType=0x1,
            subtype=0x0,
            date=(0, 0),
        ),
        kids=[
            StringFileInfo([
                StringTable(
                    "041204B0",
                    [
                        StringStruct("CompanyName", APP_AUTHOR),
                        StringStruct("FileDescription", APP_DISPLAY_NAME),
                        StringStruct("FileVersion", version_text),
                        StringStruct("InternalName", APP_DISPLAY_NAME),
                        StringStruct("OriginalFilename", app_exe_name()),
                        StringStruct("ProductName", APP_DISPLAY_NAME),
                        StringStruct("ProductVersion", version_text),
                    ],
                )
            ]),
            VarFileInfo([VarStruct("Translation", [0x0412, 1200])]),
        ],
    )


def build() -> int:
    script_dir = Path(__file__).resolve().parent
    os.chdir(script_dir)
    if str(script_dir) not in sys.path:
        sys.path.insert(0, str(script_dir))

    exe_name = app_exe_name()
    print(f"빌드를 시작합니다... ({APP_DISPLAY_NAME} {APP_VERSION})")
    
    # 일반 빌드에도 하네스와 같은 lock 검사를 적용한다. 전역 Python의
    # 구형 Qt로 빌드하면 소스에서 해결한 컬러 이모지 잘림이 EXE에 재발한다.
    from tools.verify import doctor

    try:
        environment = doctor(script_dir)
    except (OSError, ValueError) as e:
        print(f"빌드 환경 확인 실패: {e}")
        return 2
    if environment["errors"]:
        print(f"빌드 환경 확인 실패 (Python: {sys.executable})")
        for error in environment["errors"]:
            print(f"  - {error}")
        print("프로젝트 .venv의 Python 3.13과 requirements-lock.txt를 확인하세요.")
        return 2

    # 이전 인터프리터로 만든 분석 결과와 바이너리 캐시를 재사용하지 않는다.
    spec_path = script_dir / "build.spec"
    try:
        subprocess.check_call([
            sys.executable, "-m", "PyInstaller", "--clean", "--noconfirm", str(spec_path)
        ])
        print("\n" + "="*40)
        print("빌드가 성공적으로 완료되었습니다!")
        print(f"출력 파일: dist/{exe_name}")
        print("="*40)
        return 0
    except subprocess.CalledProcessError as e:
        print(f"\n빌드 중 오류가 발생했습니다: {e}")
        return 1
    except OSError as e:
        print(f"\n빌드 환경 오류: {e}")
        return 2

if __name__ == "__main__":
    sys.exit(build())
