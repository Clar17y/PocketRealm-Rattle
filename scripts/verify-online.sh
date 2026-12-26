#!/usr/bin/env bash
# Exercise the online components without starting or changing the local game.
set -euo pipefail
umask 077
source "$(dirname -- "$0")/common.sh"
check_compiler
[[ $(uname -sm) == 'Linux x86_64' ]] || fail 'Use x86-64 Linux.'
python3 -B -m unittest discover -s online -t . -p 'test_*.py'
"${bazel_cmd[@]}" test --test_output=errors --remote_download_regex='.*[.]verdict([.]axioms)?$' \
    //online/policy:online_policy_test //online/redis:lockouts_test //online/redis/probe:probe \
    //online/turns:turn_service_test //online/turns/probe:probe \
    //online/health:health_service_test //online/health/probe:probe \
    //bank:bank_test //realm/accounts:accounts_test //realm/http:localhttp_test
for binary in bazel-bin/online/{redis,turns,health}/probe/probe; do
    cmp "$binary" "$binary.verdict"
    [[ ! -e $binary.verdict.axioms && ! -L $binary.verdict.axioms ]] || fail "Unexpected axioms in $binary."
    sha256sum "$binary"
done
exec python3 -B -m online.lab
