"""The subcommands of a release and a nightly."""

from __future__ import annotations

from argparse import ArgumentParser, Namespace

from molcrafts_ci.cli.base import Command, optional_path
from molcrafts_ci.config import Config, ConfigError
from molcrafts_ci.nightly import NightlyPackage
from molcrafts_ci.release import Release, dist_version, file_version


class ReleaseReadyCommand(Command):
    name = "release-ready"
    help = "Release: on a v* tag, the tag is the version, is on master, and ci passed"

    def arguments(self, parser: ArgumentParser) -> None:
        version = parser.add_mutually_exclusive_group(required=True)
        version.add_argument(
            "--dist", type=optional_path, help="Directory of the built wheel and sdist"
        )
        version.add_argument(
            "--version-file",
            type=optional_path,
            help="A Cargo.toml, pyproject.toml or version file",
        )
        version.add_argument("--version", help="The version itself")

    def run(self, args: Namespace) -> int:
        if args.dist:
            version = dist_version(args.dist)
        elif args.version_file:
            version = file_version(args.version_file)
        else:
            version = args.version
        Release.from_environment(version).require_ready()
        return 0


class NightlyCommand(Command):
    name = "nightly"
    help = "Nightly: rename the [nightly] package and version it"

    def arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--version", help="Use this version (one for every OS of a nightly)")
        parser.add_argument(
            "--print-version", action="store_true", help="Only print the nightly version"
        )
        self.root(parser)

    def run(self, args: Namespace) -> int:
        config = Config.load(args.root)
        if config.nightly is None:
            raise ConfigError(f"{config.path}: no [nightly] table")
        package = NightlyPackage(args.root, config.nightly)
        if args.print_version:
            print(package.version())
            return 0
        version = args.version or package.version()
        package.stamp(version)
        print(version)
        return 0
