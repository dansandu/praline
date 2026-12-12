#!/usr/bin/env bash

SCRIPT_DIRECTORY=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &> /dev/null && pwd)

ORGANIZATION="dansandu"

if [[ $# -lt 1 ]]; then
    echo "Usage: $0 <version> [mode]"
    exit 1
fi

VERSION="$1"

if [[ $# -lt 2 ]]; then
    SCRIPT_BUILD_MODE="debug"
else
    SCRIPT_BUILD_MODE="$2"
fi

build_project()
{
    local project="$1"
    local url="https://github.com/$ORGANIZATION/$project/archive/refs/tags/$VERSION.tar.gz"
    local temporary_directory
    local status

    echo "Removing existing $project $VERSION packages"

    rm -f "$SCRIPT_DIRECTORY/.repository/packages/$ORGANIZATION-$project-"*"-$VERSION.tar.gz"

    echo "Building $project $VERSION"

    temporary_directory=$(mktemp -d) || return 1

    curl --fail --silent --show-error --location "$url" |
        tar --extract --gzip --strip-components=1 --directory="$temporary_directory" &&
        (cd "$temporary_directory" && praline.py clean && praline.py --mode="$SCRIPT_BUILD_MODE" deploy)
    status=$?

    rm -rf "$temporary_directory"

    if [[ $status -ne 0 ]]; then
        echo "Failed to build $project $VERSION"
    fi

    return $status
}

set -o pipefail

build_project journey &&
    build_project service_runner &&
    build_project radiance &&
    build_project ballotin &&
    build_project math &&
    build_project canvas &&
    build_project chocolate &&
    build_project glyph &&
    build_project farseer
