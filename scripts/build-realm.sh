#!/usr/bin/env bash
# Build a self-contained local game directory. Keep save data outside the build.
set -euo pipefail
umask 077
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
check_compiler
[[ $(uname -sm) == 'Linux x86_64' ]] || fail 'Use x86-64 Linux.'
sha256sum --strict -c <<'HASHES'
edf6cf15f019aa6a615b2d9416a015831f2579ca97fcd11e980b26a389e242d6  realm/CONTRACT.md
68537b8f0083fe7fb67d1541bc82b8bd31c9e2ae7bc61beecd891c3f96420b46  realm/field/CONTRACT.md
26338dc31cf7094ad411820a6177946647303ad001ef2bb618f92a4d6a95291f  realm/workshop/CONTRACT.md
60187efa89342edea01ba1637a607652eccda536b7891b5629c37159ca96d200  realm/wilds/CONTRACT.md
26a1a5336e879d5f29e987c69cb705e53b9a3ec2a4b365e166c868a68cfd2eca  realm/trail/CONTRACT.md
dab931cc43b16cf0dc9fda3281429a0f3a46487a549765d4afb640da5e43b3be  realm/rooms/CONTRACT.md
8f5a543418d31d4b6717dd5838c2a99cd98e1c8bafe86bacad4b7df0215f59b8  realm/kit/CONTRACT.md
631b37bf07727be00b3f9285dfe917436d3a6a5f41ab0d6ffce73851d5440112  realm/pack/CONTRACT.md
1d18ec785d39ef50d9a7d6f1c8270bb08102805af5576a33e750f64064470a42  realm/atlas/CONTRACT.md
9a7f4565b48a401582f92343d3ef4522c902317c6b11e8dcf90de0fb4e9ad464  realm/frontier/CONTRACT.md
339874bcc6f94a3ad6561fb64f9fcc54085c6d92a214c9092944f8aec1fc0290  realm/vault/CONTRACT.md
f8fd9b9f1e90dc02287b6932faab8b84be4794995ab151ff23bf8e161f3264eb  realm/attributes/CONTRACT.md
389f32503807bef99d7609764ab7cdabb6a659a56717c961b7c433ffc4b5b6b0  realm/outfit/CONTRACT.md
99a84773496b191ca64470d379fd47cf29253e70321bd9f71fafc92ee65745df  realm/styles/CONTRACT.md
df7ccac16b189ab4115ee49bb10d8b039fbd4001b213996ee62ed240866ba864  realm/arrival/CONTRACT.md
8fb77abbdaf091a917c6eedb10f5ac4049375efd415642967b258efb8411478c  realm/talents/CONTRACT.md
0cc1243265e8efb826f3eff29e52a5b1df01854fd3dc78ff1e2eaa67d8b97a58  realm/rotations/CONTRACT.md
ec2c1673c023093f810fd8b6ba80df4c91daf2d4e9a2c763f304f223f1ec9c4e  realm/tactics/CONTRACT.md
e872c06e51b2522b9210a256b52130da29bf3eec3b0ce98b82a8936830787436  realm/artisan/CONTRACT.md
d097b9cfa6653b5e22e24e902fd3c1f648728520b4e64b468d531757f08a4f6c  realm/smith/CONTRACT.md
fd599c4807a9bfd526f4059f958a90bb690ef07e7e8e1467d6d39675dd5657dc  realm/ambushes/CONTRACT.md
d54b97db99e8669c59eace07addcd7dc41ba8d200fab8d79b3a0ab29b930d69f  realm/forge/CONTRACT.md
e09c84c506f77bbfe66b67bd2d4bacb237b109555e596d837c2198914d775554  realm/quests/CONTRACT.md
b8e4c42b379c250adce975bce30363c493f2055c127046bc38244a89df9f7e50  realm/tokens/CONTRACT.md
454a13489634b465b3a9cfbb69348484325163f739ef2bdf397eb00610dca543  realm/friends/CONTRACT.md
c161b5817e1579638d141c899e667b4f1b0087248214c2d78660d33318d45f32  realm/badges/CONTRACT.md
36a543c36b3c15c2aec7d730eda2340302897d757008259da78aaa1c1a74bf58  realm/rewards/CONTRACT.md
5fc93fd358ced0b46fc2ab16ab33d909131b13884116b475fd67e5c2432b20ab  realm/gifts/CONTRACT.md
7c9eef5925f24df0ae917284121bc9f08ff27e41ed7a090b08a2eeaa9cb28a2a  realm/mail/CONTRACT.md
555c66605a7c553e484129f99b0137c5b0179d91ebcd40d3db5f4472057cefe7  realm/standings/CONTRACT.md
dd7d16dc1dfc55685d072195402d247bb9d45220876b43a965bcbbff7b57ec7e  realm/shop/CONTRACT.md
64825097b2d4be311d903a1405fc96a49e5130d0046cd6c6c442c3cef8a82a03  realm/casino/CONTRACT.md
6302fbf669b7add63f05e463bea43201ed1b1ecf5b3f132c4e666c957127d69e  realm/guilds/CONTRACT.md
764367c4614b38e3eac6067c6363b413cf11ef10af7d45659a570458e6a37a92  realm/encounters/CONTRACT.md
a611bb8cb1507f547407419eeef28b8d116acc99c7c17cce754889ecd0ed8c85  realm/pvp/CONTRACT.md
ba2087403831a2b279fa33298922b3cf32c806cd3722e84a16388588549c73df  realm/accounts/CONTRACT.md
4d01dcbd1d65aaf39c9dc1cc7e64d6d13ae3ee23a207f35c613aed64a8f66727  realm/vex/CONTRACT.md
0fda9018241ec16c4669eb3e3c495d5969e7a01b4661deccdf84db79d782a9cf  realm/bestiary/CONTRACT.md
7d8b60098131d4d3d03e6059ba74887e673c15aae86c9668c6c84ca5ab24d0c5  realm/worldevents/CONTRACT.md
2060e35f870351e94b983bcede6df101e3132d4e77bc5ba0154384a133ec0900  realm/salvage/CONTRACT.md
ba940dde9175cbf02562eb834872daba2894cfcbdb95415040f04c2671f5411a  realm/connections/CONTRACT.md
3cda8497a530e37a8694584f7ccba005a19c524e40a750607442f06a55167184  realm/operations/CONTRACT.md
91fafd5bde48559c557c46d47ff5a5758dd59568a621885e88d6197aa8ac8ad3  realm/siteplay/CONTRACT.md
1cf1ab587f555a09b8fcd2ec971382b4d6509972a2fe7d7acaf30cbb9e884d24  realm/raids/CONTRACT.md
e23d4cd47ea2900981ec71ee601a7ec54a67158622ea90c61ab8a5b191cbc8cf  realm/wiki/CONTRACT.md
7591686e5088efe1044d711107295877f11fb8a315949194f4c2ebe22a97b972  realm/tutorial/CONTRACT.md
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
