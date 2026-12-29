#!/usr/bin/env bash
# Build a self-contained local game directory. Keep save data outside the build.
set -euo pipefail
umask 077
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
check_compiler
[[ $(uname -sm) == 'Linux x86_64' ]] || fail 'Use x86-64 Linux.'
sha256sum --strict -c <<'HASHES'
6e38ed3f2eaf0f30eea866761df86efba0031fb5eefe06103adedacc8ca314be  realm/CONTRACT.md
68537b8f0083fe7fb67d1541bc82b8bd31c9e2ae7bc61beecd891c3f96420b46  realm/field/CONTRACT.md
26338dc31cf7094ad411820a6177946647303ad001ef2bb618f92a4d6a95291f  realm/workshop/CONTRACT.md
60187efa89342edea01ba1637a607652eccda536b7891b5629c37159ca96d200  realm/wilds/CONTRACT.md
26a1a5336e879d5f29e987c69cb705e53b9a3ec2a4b365e166c868a68cfd2eca  realm/trail/CONTRACT.md
dab931cc43b16cf0dc9fda3281429a0f3a46487a549765d4afb640da5e43b3be  realm/rooms/CONTRACT.md
8f5a543418d31d4b6717dd5838c2a99cd98e1c8bafe86bacad4b7df0215f59b8  realm/kit/CONTRACT.md
cb2810ac2087c455159661d6a9de91c0ad0851e6f23484bb4c23dbd2a7cb333a  realm/pack/CONTRACT.md
1d18ec785d39ef50d9a7d6f1c8270bb08102805af5576a33e750f64064470a42  realm/atlas/CONTRACT.md
9a7f4565b48a401582f92343d3ef4522c902317c6b11e8dcf90de0fb4e9ad464  realm/frontier/CONTRACT.md
339874bcc6f94a3ad6561fb64f9fcc54085c6d92a214c9092944f8aec1fc0290  realm/vault/CONTRACT.md
f8fd9b9f1e90dc02287b6932faab8b84be4794995ab151ff23bf8e161f3264eb  realm/attributes/CONTRACT.md
389f32503807bef99d7609764ab7cdabb6a659a56717c961b7c433ffc4b5b6b0  realm/outfit/CONTRACT.md
99a84773496b191ca64470d379fd47cf29253e70321bd9f71fafc92ee65745df  realm/styles/CONTRACT.md
cae50cb68c37a96679bc75ca682f91e93e7f97380af5c18f36d88abf72191b09  realm/arrival/CONTRACT.md
9e3bcebcd4e8e0c1a6b9c2e140cdb8fc438076926b288e2356456bd409496962  realm/talents/CONTRACT.md
01cd6e276998d55718e1cf948bf29652a183ace7382878ab0ad54ea2b31286bd  realm/rotations/CONTRACT.md
30011439df6e24ab0c02e8d3010e6e278a0ffd368fa3ddffa9315b8a3533a0f4  realm/tactics/CONTRACT.md
e872c06e51b2522b9210a256b52130da29bf3eec3b0ce98b82a8936830787436  realm/artisan/CONTRACT.md
d097b9cfa6653b5e22e24e902fd3c1f648728520b4e64b468d531757f08a4f6c  realm/smith/CONTRACT.md
faecc41bf06adaec430232c6856492a3e294167f407de9e2779ad9a486134cea  realm/ambushes/CONTRACT.md
d54b97db99e8669c59eace07addcd7dc41ba8d200fab8d79b3a0ab29b930d69f  realm/forge/CONTRACT.md
febb4257be0cea1ba557474da741e73d607af94609457b0e26475aea89816373  realm/quests/CONTRACT.md
0af4f589534401936e838ed26e8f7e457691698bfeadda639f4f3e649e77aa31  realm/tokens/CONTRACT.md
0a125c0c5f834bd7de06bb64d61c47edf79c004773301e160e311d7de7e6b36e  realm/friends/CONTRACT.md
3e0d69820de0eb203cb8655ca86a0e699bec8591d2dd75d65f3637bbcaa90df2  realm/badges/CONTRACT.md
36a543c36b3c15c2aec7d730eda2340302897d757008259da78aaa1c1a74bf58  realm/rewards/CONTRACT.md
5fc93fd358ced0b46fc2ab16ab33d909131b13884116b475fd67e5c2432b20ab  realm/gifts/CONTRACT.md
b2fce9b31e72abc453753f677f21ad68fac22f48a53943b975b234328855a1a1  realm/mail/CONTRACT.md
d7d8514a58ab32733837592e543060d541a1168bc0559eeffb1bcad5443d2062  realm/standings/CONTRACT.md
a5b5e1cd16ad7d4895119df46c0b9805608eba00bf45af9a129549ea0fd0e7c8  realm/shop/CONTRACT.md
6b22ea27e86a157873318ad19edbcc239cf6be5e2c1239cf8913578b68d01856  realm/casino/CONTRACT.md
8e8dfa5fa491bbddcc941839299c5d1fd9e79d485301da4cfa21f9fd3d76e3d5  realm/guilds/CONTRACT.md
470eaa4c4b64807f1e06bd590ae97ea34be53213fe8b9e02fa983c7ac6cfc8ef  realm/encounters/CONTRACT.md
189126373aca165a07963cef64d1c4fd31f95bbe1e3f4ed15b875c0d757d0853  realm/pvp/CONTRACT.md
5bf0dfe094e577f34eaa4a709afbf3e5457c1737c0dcbda90b138ecd7fafd2ce  realm/accounts/CONTRACT.md
642d176be493c5b9d6372636146da73ed8c4c6e6e9fd2f8ef769ef0cfcf45eb7  realm/vex/CONTRACT.md
0fda9018241ec16c4669eb3e3c495d5969e7a01b4661deccdf84db79d782a9cf  realm/bestiary/CONTRACT.md
a049b039589d59a2749301503592d9043462a2539cee4f5a09473359f78ca604  realm/worldevents/CONTRACT.md
2060e35f870351e94b983bcede6df101e3132d4e77bc5ba0154384a133ec0900  realm/salvage/CONTRACT.md
ba940dde9175cbf02562eb834872daba2894cfcbdb95415040f04c2671f5411a  realm/connections/CONTRACT.md
d3112894280fdeb6a24c6991a70768a4461a968de8d40051dbafdd2152783a20  realm/operations/CONTRACT.md
94836fe1d56459ccd0358ee44703d8d5da4f7b6861a89828c42fc508551ea9bb  realm/siteplay/CONTRACT.md
d610d0313ca13e7b17c20501044e8a4898eda80a5840e96850e1e51bd33d0e30  realm/raids/CONTRACT.md
2583ce9b1e238cba54778be58e73abde17346e268b33898a8b0e5e4a3a03cb4f  realm/wiki/CONTRACT.md
8c94a0ff2a2d61c96f61024c92f79221d59fa1fdb19aa37fc2c51a2a8dc76db3  realm/tutorial/CONTRACT.md
f1bd79ed69430a8860ba13d9e82e3165b01eecae2b326aacca7aab5d262fee38  realm/journeys/CONTRACT.md
b0196e237549034776e940f525abf6e1bcbbd7540cb4e098bfc73dfc4e02362f  realm/seasons/CONTRACT.md
d0f260181199f9406f2f230dfcef5a420eb09bb466e89187fcd499d00570d032  realm/chat/CONTRACT.md
42f6a1d59f600fb45973f2aa6c27cf77a68200418df4094ea479d16f76f68a58  realm/gate/specs/Lib.antt
HASHES
"${bazel_cmd[@]}" build --remote_download_regex='.*[.]verdict([.]axioms)?$' //realm/app:pocketrealm
assets=ordered/realm
mkdir -p "$assets"
bundle=$(mktemp -d "$assets/game-XXXXXXXX")
binary=bazel-bin/realm/app/pocketrealm
cmp "$binary" "$binary.verdict"
[[ ! -e $binary.verdict.axioms && ! -L $binary.verdict.axioms ]] || fail 'Unexpected application axioms.'
install -m700 "$binary" "$bundle/pocketrealm"
cmp "$bundle/pocketrealm" "$binary.verdict"
python3 -B realm/assets.py "$bundle/assets"

# Preserve the pinned game's license and the compiler and library notices.
upstream=deps/rattle/rattle
mkdir "$bundle/notices"
cp "$upstream/LICENSE" "$upstream/NOTICE" "$bundle/notices/"
(
    cd "$upstream"
    find library -type f \( -name 'LICENSE*' -o -name 'NOTICE*' -o -name 'COPYING*' \) -print0 |
        tar --null -T - -cf -
) | tar -C "$bundle/notices" -xf -
install -m700 scripts/play-realm.sh "$bundle/play"
sha256sum "$bundle/pocketrealm"
printf 'Playable directory %s\n' "$bundle"
