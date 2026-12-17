# KeyflawX 1.0 build record

- Base: uploaded \`KeyflawX-1.7.2-universal.apk\`
- Base SHA-256: \`3ee02a7e81a92b9cc895d2c65d08414bce2d1423d0b2f795c926084acd9cf59a\`
- Output: \`KeyflawX-1.0-mod.apk\`
- Output SHA-256: \`b6096fce2be1bdc9f78a3f3e0bb39522432e51f3f2dd6951551253ef4b325a9e\`
- Output size: 128,614,954 bytes
- Application ID: \`com.eureka.keyflawx\`
- Version name/code: \`1.0\` / \`1\`
- \`classes3.dex\` SHA-256: \`b8c97851c615f84519c1a19bff1dc52e3f01b0cbb3c3dd549da3155fb24ece0f\`
- Local signing: self-signed JAR/v1 certificate; a GitHub Actions rebuild uses Android \`apksigner\` to produce v2/v3 signatures.

The unsigned payload was reproduced from the exact 1.7.2 source APK and compared entry-by-entry with the unsigned payload used for the delivered local 1.0 build. Every APK payload entry matched. The final signed APK was checked for ZIP integrity and signature verification locally. Physical-device verification remains a separate test.
