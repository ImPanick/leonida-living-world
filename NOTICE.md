# Licensing and attribution

Leonida Living World's original code, documentation and artwork are independently
authored under the root [MIT license](LICENSE), copyright ImPanick. This does not
relicense third-party material. The Python simulation contains no SDK bindings.

## External ViceHook SDK

The optional C++ add-on uses public ViceHook SDK headers and the external
`SDK/lib/ViceHook.lib` **import library**, maintained by 0x000NULL:

| SDK | Pinned source | Applicable upstream notice |
| --- | --- | --- |
| 0.16.0 | `b0992801087c635fb814ad86db1603e0095e791e` | [v0.16.0 NOTICE](https://github.com/0x000NULL/vicehook/blob/v0.16.0/NOTICE.md) |
| 0.31.0 | `60c0211c291f393e3c40af2499aa32ddd30b3dd2` | [v0.31.0 NOTICE](https://github.com/0x000NULL/vicehook/blob/v0.31.0/NOTICE.md) |

ViceHook's own SDK code is MIT. Its applicable copyright and complete permission
notice are retained in [licenses/ViceHook-MIT.txt](licenses/ViceHook-MIT.txt),
unchanged from both tags' `LICENSE`. Header wrappers may be compiled into the
add-on; the import library resolves external ViceHook exports. SDK headers,
import library, runtime loader and menu host are not distributed by this project.
ViceHook remains a separately installed prerequisite.

## GTA VI NativeDB — CC BY 4.0

As credited by both upstream notices, the GTA VI NativeDB contributors supplied
the database obtained from ScriptHook VI (`github.com/modpapi/scripthook-vi`,
formerly `nativedb/db/1794606036/native_table_full.json`, commit `505c54a`).
ViceHook preserves it as `data/natives-1794606036.json` and adapts it into
`sdk/inc/natives.h` with `tools/gen_natives.py`.

Names, identifiers and signatures selected from that SDK by this project's
build-only binding checker derive from that database. The selection and compiled
wrapper calls are adaptations; SDK definitions are not modified. Credit remains
with the NativeDB contributors and ViceHook's documented adaptation, under
[Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/)
([license text](https://creativecommons.org/licenses/by/4.0/legalcode)).
This license covers only contributor-held database rights; it grants no rights
over GTA VI, Rockstar/Take-Two assets, code, binaries or trademarks. No ScriptHook
VI code, database dump, runtime or loader is included here.

## Compiler runtime notices

The reviewed Windows build uses independently installed Zig 0.13.0. Statically
linked compiler/C++/CRT support may include the following unmodified runtime
material. Applicable upstream license records are retained separately from the
original project license; no compiler executable, runtime DLL or toolchain source
is bundled. A different compiler or linkage profile requires another review.

| Runtime source in [Zig 0.13.0](https://github.com/ziglang/zig/tree/0.13.0) | Retained record |
| --- | --- |
| Zig compiler-rt support, root LICENSE | [Zig MIT](licenses/Zig-MIT.txt) |
| `lib/libcxx/LICENSE.TXT` | [libc++ Apache 2.0 with LLVM exceptions and retained legacy notices](licenses/LLVM-libcxx.txt) |
| `lib/libcxxabi/LICENSE.TXT` | [libc++abi notices](licenses/LLVM-libcxxabi.txt) |
| `lib/libunwind/LICENSE.TXT` | [libunwind notices](licenses/LLVM-libunwind.txt) |
| `lib/libc/mingw/COPYING` | [MinGW-w64 ZPL 2.1 and upstream exception statement](licenses/MinGW-w64.txt) |

These records conservatively accompany the static build. Before any public binary
release, review its actual linked components and any file-specific exceptions;
the current CI compiles and verifies experimental packages without publishing
binary artifacts. See the public [release policy](https://github.com/ImPanick/leonida-living-world/blob/main/docs/RELEASE_POLICY.md).

## Distribution scope

Native build output and the allowlisted native ZIP retain this file, the project
MIT license, applicable SDK MIT notice and compiler-runtime license records. Python wheels/source packages also
retain the scoped notices; their presence does not imply an SDK runtime is bundled.
Upstream notices for components used only inside ViceHook's separately installed
runtime are not presented as dependencies of this add-on. A new dependency or
compiled component requires a fresh license/provenance review before distribution.

Rockstar Games and Take-Two retain their respective rights. This project is
unofficial and is not affiliated with or endorsed by them. Original branding and
artwork grant no permission over their marks. A redistribution review finding no
obvious copied game material does not establish immunity from legal claims.
