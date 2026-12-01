# shellcheck shell=bash
# SPDX-License-Identifier: Apache-2.0
#
# Functions shared by smoke.sh, e2e.sh and demo.sh, which source this file; it is never run on its
# own. Each script keeps the functions whose behaviour differs between them (compose, diagnose,
# cleanup, wait_for). Before sourcing, the script sets:
#
#   lib_name   its short name: the prefix of every message and of its temp dir bothy-<name>.*
#   root       the repository root
#
# The functions read the variables step, tmp, tmp_made and project of the script and call its
# compose function. Compatible with bash 3.2 (the default shell of macOS).
# shellcheck disable=SC2034,SC2154 # lib_name, root, step, tmp_made and project belong to the caller

say() { printf '%s: %s\n' "$lib_name" "$*" >&2; }
announce() { step="$1"; say "$1"; }
precondition() { say "$*"; exit 2; }

# default_image returns the tag `make image` writes, as `make print-image` of the root Makefile
# prints it (IMAGE_NAME:IMAGE_TAG with the version of services/server/VERSION). The flags of an
# outer make (MAKEFLAGS) still apply, so `make portability IMAGE_TAG=x` looks for the tag x.
default_image() {
	command -v make >/dev/null 2>&1 ||
		precondition "make is not on PATH; it prints the default image (make print-image), or set the image variable of this script"
	make --no-print-directory -s -C "$root" print-image
}

# version_ge reports whether version $1 is at least $2 (numeric per component, a leading v and a
# suffix after the numbers ignored).
version_ge() {
	local a b i x y
	a="${1#v}"
	b="${2#v}"
	a="${a%%[!0-9.]*}"
	b="${b%%[!0-9.]*}"
	for i in 1 2 3; do
		x="$(printf '%s' "$a" | cut -d. -f"$i")"
		y="$(printf '%s' "$b" | cut -d. -f"$i")"
		x="${x:-0}"
		y="${y:-0}"
		if [ "$x" -gt "$y" ]; then return 0; fi
		if [ "$x" -lt "$y" ]; then return 1; fi
	done
	return 0
}

# hex prints $1 random bytes as hex.
hex() { od -An -N"$1" -tx1 /dev/urandom | tr -d ' \n'; }

# free_port returns a port of 127.0.0.1 the kernel hands out for port 0 (its ephemeral range, so
# never a reserved port of the host rules); the stack binds it right after.
free_port() {
	uv run --project "$root/tools" --locked --quiet python -c \
		'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()'
}

# remove_tmp removes the temp dir, but only the directory mktemp -d created for this run.
remove_tmp() {
	if [ -n "$tmp" ] && [ "$tmp" = "$tmp_made" ] && [ -d "$tmp" ]; then
		case "$tmp" in
		*/bothy-"$lib_name".*) rm -rf "$tmp" ;;
		esac
	fi
}

# leftovers prints every container, volume and network of the project that still exists.
leftovers() {
	local label="label=com.docker.compose.project=$project"
	docker ps -a --filter "$label" --format '{{.Names}}'
	docker volume ls --filter "$label" --format '{{.Name}}'
	docker network ls --filter "$label" --format '{{.Name}}'
}

# exit_code returns the exit code of the one-shot container of service $1.
exit_code() {
	local id
	id="$(compose ps --all --quiet "$1")"
	[ -n "$id" ] || { say "no container of $1"; return 1; }
	docker inspect --format '{{.State.ExitCode}}' "$id"
}
