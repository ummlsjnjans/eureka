# DEX string-data validation fix — 2026-12-15

## User-reported crash

The modified APK failed at process startup with:

`String data shorter than indicated utf16_size 72`

Android then reported that it could not load `com.google.android.gms.ads.MobileAdsInitProvider`. The missing provider was secondary: ART rejected a DEX file while creating the class loader, so classes from the APK could not be loaded.

## Exact cause reproduced

The Tools toolbar patch replaced the original 36-character DEX string at string ID 26061 (`ToolbarRequester is not initialized.`) with the 5-character string `Tools`. It wrote the shorter string_data_item at the original location but did not repack the remaining sequential string_data section.

Individual string_id lookups still appeared valid, which is why the earlier static test missed the corruption. ART also traverses the packed `string_data_item` section using the DEX map list. That walk reached item 26062, read a declared UTF-16 size of `0x72`, and encountered a NUL terminator early. This reproduces the exact reported error on the delivered APK.

The untouched original-control DEX passes the same sequential walk.

AOSP's DexFileVerifier implements this sequential string_data_item validation and emits the exact "String data shorter than indicated utf16_size" diagnostic when it encounters an early NUL. Source: https://android.googlesource.com/platform/art/+/master/libdexfile/dex/dex_file_verifier.cc

## Fix applied to the Tools patch

- Keep the replacement string_data_item at the original 36 UTF-16 units and 36 encoded bytes by storing `Tools` plus 31 trailing spaces.
- Call `java.lang.String.trim()` on the padded string immediately before invoking the toolbar renderer, so the visible label passed to the UI is exactly `Tools`.
- Expand the inserted toolbar bytecode to include the trim call and move-result instruction; update the branch targets and code-item size accordingly.
- Preserve string_id sort order; the padded `Tools` value remains between the original neighboring strings.
- Extend the toolbar test to verify the String.trim invocation and its register arguments.

## New regression test

The toolbar test now walks the `string_data_item` section sequentially for every DEX file using the DEX map list. It validates each declared UTF-16 length, modified-UTF-8 continuation bytes, NUL terminator, and corresponding string_id offset. It also retains the existing checksum, ZIP, symbol, and invoke-register tests.

## Runtime status

The static reproduction and root cause are confirmed. The corrected workflow still requires a fresh GitHub Actions build and a physical-device launch test. A passing build is not a runtime guarantee.
