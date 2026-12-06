# Troubadour — iPad Pro 12.9-inch (2015 / iOS 9)

This is a **separate build variant** based on upstream `main`. The original
`Makefile` is deliberately unchanged. To build this variant on macOS, with
Theos and the iOS 9.3 SDK:

```sh
export THEOS="$HOME/theos"
export PATH="$(brew --prefix gnu-sed)/libexec/gnubin:$(brew --prefix grep)/libexec/gnubin:$PATH"
make -f Makefile.ipadpro clean package FINALPACKAGE=1 Troubadour_USE_MODULES=0 ADDITIONAL_OBJCFLAGS='-DOS_OBJECT_USE_OBJC=0'
```

The variant uses only `arm64` and deployment target 7.0. A compiled launch
storyboard and selected iOS 9 bundle metadata allow native-sized launch. The
system `xcrun vtool` rewrites the linked Mach-O's `LC_VERSION_MIN_IPHONEOS`
SDK from the legacy linker value to 9.3, retaining minimum iOS 7.0. Theos
then re-signs the executable before packaging. No Python patching script is
included in the repository or needed during compilation.

**Important:** this Apple `vtool` implementation has not yet been validated
on the physical device. A known-good thin arm64 build with a different
post-link patching method exists separately. Check `lipo`/`otool` on the
new package and test the iPad before submitting a PR.

The two editions share the original bundle/package identifier, so they are
separate source/build variants, **not two simultaneously installable apps**.
The Legacy edition remains at the pristine upstream commit.
