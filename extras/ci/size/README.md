# Code size regression check

`sizes.py` compiles a fixed set of sketches for a set of boards and records
flash/RAM usage and the size of every symbol (`nm`). Comparing two runs (base
branch vs. PR head) shows exactly which sketch grew and which symbols caused
it. The `.github/workflows/code-size.yml` workflow runs it on every PR and fails
if anything grew or stopped compiling (a `size-increase-ok` label accepts an
intended growth: the report is still produced).

```
extras/ci/size/
├── sizes.py        measure / compare (Python standard library only)
├── config.json     boards (FQBNs with a {vendor} placeholder) and sketch globs
└── sketches/       small sketches exercising one area each
```

The sketches are chosen so the compiler cannot fold the interesting code away
(e.g. `volatile` inputs in `PrintNumbers`), and they cover the paths where the
ArduinoCore-api port could add weight: `Print` number formatting, `Stream`
parsing, `String`, `HardwareSerial`, `SPI`/`Wire` used directly and through
the api interfaces (`*Polymorphic`), interrupts and timing. The examples of the
bundled libraries are measured too.

## Running locally

Install the two versions of the core as sketchbook platforms with different
vendor names (symlinks or junctions), e.g. `~/Arduino/hardware/base/avr` →
a checkout of `master` and `~/Arduino/hardware/head/avr` → your branch, plus
`arduino-cli core install arduino:avr` for the toolchain. Cores built on
ArduinoCore-api need `cores/arduino/api` → `ArduinoCore-api/api`.

```sh
python3 extras/ci/size/sizes.py measure --vendor base --label master -o base.json
python3 extras/ci/size/sizes.py measure --vendor head --label mybranch -o head.json
python3 extras/ci/size/sizes.py compare base.json head.json --report report.md
```

Useful options: `measure --only-board uno --only-sketch String -j 8
--cli-config path/to/arduino-cli.yaml`, `compare --all` (list unchanged builds
too), `--flash-tolerance N` / `--ram-tolerance N` (bytes) and the `-pct`
variants. A failed build is retried once before being reported.

`--compile-arg` (repeatable) passes extra arguments to `arduino-cli compile`,
for instance to measure another toolchain against the default one:
`--compile-arg=--build-property=compiler.path=/opt/avr-gcc-15/bin/`.
arduino-cli caches the compiled core per board, not per compiler, so use a
separate `--cli-config` (or clear the cache) when switching toolchains.

The report starts with a per-board summary (min/max deltas), then lists every
regression with the symbols that changed the most.
