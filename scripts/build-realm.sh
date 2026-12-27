#!/usr/bin/env bash
# Build a self-contained local game directory. Keep save data outside the build.
set -euo pipefail
umask 077
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
check_compiler
[[ $(uname -sm) == 'Linux x86_64' ]] || fail 'Use x86-64 Linux.'
sha256sum --strict -c <<'HASHES'
f791ce893e4efa684115193b5d628bbfd68d7de2d4eb8fe48c16c828b25524a2  realm/CONTRACT.md
68537b8f0083fe7fb67d1541bc82b8bd31c9e2ae7bc61beecd891c3f96420b46  realm/field/CONTRACT.md
26338dc31cf7094ad411820a6177946647303ad001ef2bb618f92a4d6a95291f  realm/workshop/CONTRACT.md
60187efa89342edea01ba1637a607652eccda536b7891b5629c37159ca96d200  realm/wilds/CONTRACT.md
26a1a5336e879d5f29e987c69cb705e53b9a3ec2a4b365e166c868a68cfd2eca  realm/trail/CONTRACT.md
dab931cc43b16cf0dc9fda3281429a0f3a46487a549765d4afb640da5e43b3be  realm/rooms/CONTRACT.md
8f5a543418d31d4b6717dd5838c2a99cd98e1c8bafe86bacad4b7df0215f59b8  realm/kit/CONTRACT.md
8c3f731eb5eecdf4219a1d21e9ab50f347edb02829014c2ac9338387f4b2584e  realm/pack/CONTRACT.md
1d18ec785d39ef50d9a7d6f1c8270bb08102805af5576a33e750f64064470a42  realm/atlas/CONTRACT.md
9a7f4565b48a401582f92343d3ef4522c902317c6b11e8dcf90de0fb4e9ad464  realm/frontier/CONTRACT.md
339874bcc6f94a3ad6561fb64f9fcc54085c6d92a214c9092944f8aec1fc0290  realm/vault/CONTRACT.md
f8fd9b9f1e90dc02287b6932faab8b84be4794995ab151ff23bf8e161f3264eb  realm/attributes/CONTRACT.md
389f32503807bef99d7609764ab7cdabb6a659a56717c961b7c433ffc4b5b6b0  realm/outfit/CONTRACT.md
99a84773496b191ca64470d379fd47cf29253e70321bd9f71fafc92ee65745df  realm/styles/CONTRACT.md
df7ccac16b189ab4115ee49bb10d8b039fbd4001b213996ee62ed240866ba864  realm/arrival/CONTRACT.md
9e3bcebcd4e8e0c1a6b9c2e140cdb8fc438076926b288e2356456bd409496962  realm/talents/CONTRACT.md
0cc1243265e8efb826f3eff29e52a5b1df01854fd3dc78ff1e2eaa67d8b97a58  realm/rotations/CONTRACT.md
ec2c1673c023093f810fd8b6ba80df4c91daf2d4e9a2c763f304f223f1ec9c4e  realm/tactics/CONTRACT.md
e872c06e51b2522b9210a256b52130da29bf3eec3b0ce98b82a8936830787436  realm/artisan/CONTRACT.md
d097b9cfa6653b5e22e24e902fd3c1f648728520b4e64b468d531757f08a4f6c  realm/smith/CONTRACT.md
1d12790635db77f33006bc6d0e6718ada5b527243c6a09b7d4e8a558646da440  realm/ambushes/CONTRACT.md
d54b97db99e8669c59eace07addcd7dc41ba8d200fab8d79b3a0ab29b930d69f  realm/forge/CONTRACT.md
e09c84c506f77bbfe66b67bd2d4bacb237b109555e596d837c2198914d775554  realm/quests/CONTRACT.md
b8e4c42b379c250adce975bce30363c493f2055c127046bc38244a89df9f7e50  realm/tokens/CONTRACT.md
454a13489634b465b3a9cfbb69348484325163f739ef2bdf397eb00610dca543  realm/friends/CONTRACT.md
6727661eaf3171f7b95cb7936080effb7f0abbfdf1565b39fb0f72477eeb4d81  realm/badges/CONTRACT.md
36a543c36b3c15c2aec7d730eda2340302897d757008259da78aaa1c1a74bf58  realm/rewards/CONTRACT.md
5fc93fd358ced0b46fc2ab16ab33d909131b13884116b475fd67e5c2432b20ab  realm/gifts/CONTRACT.md
7c9eef5925f24df0ae917284121bc9f08ff27e41ed7a090b08a2eeaa9cb28a2a  realm/mail/CONTRACT.md
555c66605a7c553e484129f99b0137c5b0179d91ebcd40d3db5f4472057cefe7  realm/standings/CONTRACT.md
dd7d16dc1dfc55685d072195402d247bb9d45220876b43a965bcbbff7b57ec7e  realm/shop/CONTRACT.md
219d8d4d6b0ff1e197dde50e784958c7bc96fca72690e7fa50e641bd87f8e906  realm/casino/CONTRACT.md
6302fbf669b7add63f05e463bea43201ed1b1ecf5b3f132c4e666c957127d69e  realm/guilds/CONTRACT.md
764367c4614b38e3eac6067c6363b413cf11ef10af7d45659a570458e6a37a92  realm/encounters/CONTRACT.md
a611bb8cb1507f547407419eeef28b8d116acc99c7c17cce754889ecd0ed8c85  realm/pvp/CONTRACT.md
8d6aee6454b547a0c3884325e8f2235df321bce6dafd4d17024976c82e835b7d  realm/accounts/CONTRACT.md
c9a8964234aa62039cd110e01addb59e636097da331d856a030382d9f4cdb26a  realm/vex/CONTRACT.md
0fda9018241ec16c4669eb3e3c495d5969e7a01b4661deccdf84db79d782a9cf  realm/bestiary/CONTRACT.md
da165e6ff2487dfc13888c9730a271e2c9aa895528a88ee06dc475902707b5e7  realm/worldevents/CONTRACT.md
2060e35f870351e94b983bcede6df101e3132d4e77bc5ba0154384a133ec0900  realm/salvage/CONTRACT.md
ba940dde9175cbf02562eb834872daba2894cfcbdb95415040f04c2671f5411a  realm/connections/CONTRACT.md
505b15638a976b4a2b5a609db8581a647b1f7cd41d58c14a2e0d6218a765e95f  realm/operations/CONTRACT.md
91fafd5bde48559c557c46d47ff5a5758dd59568a621885e88d6197aa8ac8ad3  realm/siteplay/CONTRACT.md
59570068bfa88800ed78d509e9af04b097c5ce781226ae50e4051ede82bf2c01  realm/raids/CONTRACT.md
bff283d59bb088a28d5fd4b5fc76d0e2077648d08c9bffa661b728acac7d073f  realm/wiki/CONTRACT.md
cf5d68a67f37e69c8e24fb5df40294297902a4a4df1082c4a06bee97104eef45  realm/tutorial/CONTRACT.md
f1bd79ed69430a8860ba13d9e82e3165b01eecae2b326aacca7aab5d262fee38  realm/journeys/CONTRACT.md
4eac98a521c14a3994943b19275bf63d741cdff9f56e5c9ca6d67ebcf44a96ae  realm/seasons/CONTRACT.md
8b6817b518730cc1a5949c1d1dc318d8224298fc222da799616bb00fd8d74acb  realm/chat/CONTRACT.md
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
