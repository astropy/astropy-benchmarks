"""Benchmarks for VOTable parsing speed and memory use."""
import ctypes
import io
import sys
import numpy as np
from astropy.io.votable import parse, from_table
from astropy.table import MaskedColumn, Table

np.random.seed(42)
rng = np.random.default_rng(42)

SMALL_SIZE = 1000
MEDIUM_SIZE = 50000
LARGE_SIZE = 200000

ra_data = np.random.uniform(0, 360, LARGE_SIZE).astype(np.float32)
dec_data = np.random.uniform(-90, 90, LARGE_SIZE).astype(np.float32)
mag_data = np.random.uniform(10, 25, LARGE_SIZE).astype(np.float32)
flux_data = np.random.lognormal(0, 2, LARGE_SIZE)
count_data = np.random.poisson(100, LARGE_SIZE).astype(np.int32)
id_data = np.arange(LARGE_SIZE, dtype=np.int64)
flag_data = np.random.choice([True, False], LARGE_SIZE)
quality_data = np.random.randint(0, 256, LARGE_SIZE, dtype=np.uint8)
bool_data = rng.integers(0, 2, LARGE_SIZE, dtype=bool)
spectrum_data = rng.normal(size=(MEDIUM_SIZE, 50))

short_names = np.array([f"OBJ_{i:08d}" for i in range(LARGE_SIZE)])
filter_names = np.random.choice(['u', 'g', 'r', 'i', 'z', 'Y'], LARGE_SIZE)
classifications = np.random.choice(
    ['STAR', 'GALAXY', 'QSO', 'UNKNOWN'], LARGE_SIZE
)
long_descriptions = np.array([
    f"Extend description about a field {i//1000:04d}"
    for i in range(LARGE_SIZE)
])


def create_votable_bytes(
        table_data,
        format_type="binary2",
        bitarray_size=None):
    """Helper to create VOTables with a specific serialization."""
    votable = from_table(table_data)

    if bitarray_size is not None:
        for field in votable.get_first_table().fields:
            if field.datatype == "bit":
                field.arraysize = str(bitarray_size)

    output = io.BytesIO()
    votable.to_xml(output, tabledata_format=format_type)
    return output.getvalue()


def numeric_table():
    return Table(
        [
            ra_data[:LARGE_SIZE],
            dec_data[:LARGE_SIZE],
            mag_data[:LARGE_SIZE],
            flux_data[:LARGE_SIZE],
            count_data[:LARGE_SIZE],
            id_data[:LARGE_SIZE],
            quality_data[:LARGE_SIZE]
        ],
        names=['ra', 'dec', 'mag', 'flux', 'counts', 'id', 'quality']
    )


def short_strings_table():
    return Table(
        [
            ra_data[:LARGE_SIZE],
            dec_data[:LARGE_SIZE],
            short_names[:LARGE_SIZE],
            filter_names[:LARGE_SIZE],
            classifications[:LARGE_SIZE],
            mag_data[:LARGE_SIZE]
        ],
        names=['ra', 'dec', 'object_id', 'filter', 'class', 'mag']
    )


def mixed_table():
    return Table(
        [
            ra_data[:LARGE_SIZE],
            dec_data[:LARGE_SIZE],
            short_names[:LARGE_SIZE],
            mag_data[:LARGE_SIZE],
            flux_data[:LARGE_SIZE],
            filter_names[:LARGE_SIZE],
            classifications[:LARGE_SIZE],
            count_data[:LARGE_SIZE],
            quality_data[:LARGE_SIZE],
            flag_data[:LARGE_SIZE],
        ],
        names=[
            'ra', 'dec', 'id', 'mag', 'flux',
            'filter', 'class', 'counts', 'quality', 'detected'
        ]
    )


def empty_cells_table():
    """The mixed table with some cells empty, as in service query results."""
    table = mixed_table()
    # The share of empty cells per column type is close to that in the
    # TABLEDATA tables of the pyvo and astroquery test data.
    empty_share = {
        'mag': 0.4, 'flux': 0.2, 'filter': 0.15, 'class': 0.15, 'counts': 0.05
    }
    mask_rng = np.random.default_rng(42)
    for name, share in empty_share.items():
        mask = mask_rng.random(len(table)) < share
        table[name] = MaskedColumn(table[name], mask=mask)
    return table


def small_table():
    return Table(
        [
            ra_data[:SMALL_SIZE],
            dec_data[:SMALL_SIZE],
            mag_data[:SMALL_SIZE]
        ],
        names=['ra', 'dec', 'mag']
    )


class TimeVOTableNumeric:
    """Benchmark purely numeric fields."""

    def setup(self):
        table = numeric_table()

        self.binary_data = create_votable_bytes(
            table, "binary", bitarray_size=8)
        self.binary2_data = create_votable_bytes(
            table, "binary2", bitarray_size=8)

    def time_numeric_binary(self):
        parse(io.BytesIO(self.binary_data))

    def time_numeric_binary2(self):
        parse(io.BytesIO(self.binary2_data))


class TimeVOTableShortStrings:
    """Benchmark short-length strings."""

    def setup(self):
        table = short_strings_table()

        self.binary_data = create_votable_bytes(table, 'binary')
        self.binary2_data = create_votable_bytes(table, 'binary2')

    def time_short_strings_binary(self):
        parse(io.BytesIO(self.binary_data))

    def time_short_strings_binary2(self):
        parse(io.BytesIO(self.binary2_data))


class TimeVOTableLongStrings:
    """Benchmark long variable-length strings."""

    def setup(self):
        table = Table(
            [
                ra_data[:LARGE_SIZE],
                dec_data[:LARGE_SIZE],
                long_descriptions[:LARGE_SIZE],
                mag_data[:LARGE_SIZE]
            ],
            names=['ra', 'dec', 'description', 'mag']
        )

        self.binary_data = create_votable_bytes(table, 'binary')
        self.binary2_data = create_votable_bytes(table, 'binary2')

    def time_long_strings_binary(self):
        parse(io.BytesIO(self.binary_data))

    def time_long_strings_binary2(self):
        parse(io.BytesIO(self.binary2_data))


class TimeVOTableStringIntensive:
    """Benchmark table with string fields of various lengths."""

    def setup(self):
        table = Table(
            [
                short_names[:LARGE_SIZE],
                filter_names[:LARGE_SIZE],
                classifications[:LARGE_SIZE],
                np.random.choice(['A', 'B', 'C', 'D'], LARGE_SIZE),
                np.random.choice(['HIGH', 'MED', 'LOW'], LARGE_SIZE),
                long_descriptions[:LARGE_SIZE],
                ra_data[:LARGE_SIZE],
                dec_data[:LARGE_SIZE]
            ],
            names=[
                'id', 'filter', 'class', 'grade',
                'priority', 'desc', 'ra', 'dec'
            ]
        )

        self.binary2_data = create_votable_bytes(table, 'binary2')

    def time_string_intensive_binary2(self):
        parse(io.BytesIO(self.binary2_data))


class TimeVOTableBooleanFields:
    """Benchmark boolean/bit fields specifically."""

    def setup(self):
        table = Table(
            [
                ra_data[:LARGE_SIZE],
                dec_data[:LARGE_SIZE],
                np.random.choice([True, False], LARGE_SIZE),
                np.random.choice([True, False], LARGE_SIZE),
                np.random.choice([True, False], LARGE_SIZE),
                np.random.choice([True, False], LARGE_SIZE),
                np.random.choice([True, False], LARGE_SIZE),
                np.random.choice([True, False], LARGE_SIZE),
                np.random.choice([True, False], LARGE_SIZE),
                np.random.choice([True, False], LARGE_SIZE),
            ],
            names=[
                'ra', 'dec', 'saturated', 'flagged', 'edge_pixel',
                'cosmic_ray', 'variable', 'extended', 'public', 'calibrated'
            ]
        )

        self.binary_data = create_votable_bytes(table, 'binary')
        self.binary2_data = create_votable_bytes(table, 'binary2')

    def time_booleans_binary(self):
        parse(io.BytesIO(self.binary_data))

    def time_booleans_binary2(self):
        parse(io.BytesIO(self.binary2_data))


class TimeVOTableBitArrayOptimization:
    """Benchmark BitArray columns in Binary/Binary2 VOTables."""

    def setup(self):
        flags_8 = rng.integers(0, 2, (LARGE_SIZE, 8)).astype(bool)
        table_8 = Table({
            "ra": ra_data[:LARGE_SIZE],
            "dec": dec_data[:LARGE_SIZE],
            "mag": mag_data[:LARGE_SIZE],
            "flags": flags_8,
        })

        flags_16 = rng.integers(0, 2, (LARGE_SIZE, 16)).astype(bool)
        table_16 = Table({
            "ra": ra_data[:LARGE_SIZE],
            "dec": dec_data[:LARGE_SIZE],
            "mag": mag_data[:LARGE_SIZE],
            "flags": flags_16,
        })

        self.binary_bitarray_8_data = create_votable_bytes(
            table_8, "binary", "8"
        )

        self.binary_bitarray_16_data = create_votable_bytes(
            table_16, "binary", "16"
        )

        self.binary2_bitarray_8_data = create_votable_bytes(
            table_8, "binary2", "8"
        )

        self.binary2_bitarray_16_data = create_votable_bytes(
            table_16, "binary2", "16"
        )

    def time_bitarray_8bit_binary(self):
        """Parse BitArray with 8-bit arraysize."""
        parse(io.BytesIO(self.binary_bitarray_8_data))

    def time_bitarray_16bit_binary(self):
        """Parse BitArray with 16-bit arraysize."""
        parse(io.BytesIO(self.binary_bitarray_16_data))

    def time_bitarray_8bit_binary2(self):
        """Parse binary2 BitArray with 8-bit arraysize."""
        parse(io.BytesIO(self.binary2_bitarray_8_data))

    def time_bitarray_16bit_binary2(self):
        """Parse binary2 BitArray with 16-bit arraysize."""
        parse(io.BytesIO(self.binary2_bitarray_16_data))


class TimeVOTableMixed:
    """Benchmark for a table with mixed fields types."""

    def setup(self):
        table = mixed_table()

        self.binary_data = create_votable_bytes(table, 'binary')
        self.binary2_data = create_votable_bytes(table, 'binary2')

    def time_mixed_binary(self):
        parse(io.BytesIO(self.binary_data))

    def time_mixed_binary2(self):
        parse(io.BytesIO(self.binary2_data))


class TimeVOTableSmallOverhead:
    """Measure parsing overhead with small tables."""

    def setup(self):
        table = small_table()

        self.binary_data = create_votable_bytes(table, 'binary')
        self.binary2_data = create_votable_bytes(table, 'binary2')

    def time_small_binary(self):
        parse(io.BytesIO(self.binary_data))

    def time_small_binary2(self):
        parse(io.BytesIO(self.binary2_data))


TABLEDATA_TABLES = {
    'numeric': numeric_table,
    'short_strings': short_strings_table,
    'mixed': mixed_table,
    'empty_cells': empty_cells_table,
    'small': small_table,
}


class TimeVOTableTabledata:
    """Benchmark parsing tables stored as TABLEDATA."""

    params = list(TABLEDATA_TABLES)
    param_names = ['table']

    def setup_cache(self):
        # Runs once, in a separate process; asv passes the return value to
        # time_parse. Building the tables in setup would use up most of each
        # benchmark's time budget, leaving few timing samples.
        return {
            name: create_votable_bytes(make_table(), 'tabledata')
            for name, make_table in TABLEDATA_TABLES.items()
        }

    def time_parse(self, tables, table):
        parse(io.BytesIO(tables[table]))


def peak_added_bytes(func, *args):
    """Call ``func(*args)`` and return the peak memory it added, in bytes.

    The result is the process's peak memory after the call minus its memory
    use just before it, so the interpreter, imported modules and asv itself
    are left out. This assumes the process has not used more memory earlier
    than it uses when the call starts. That holds in the fresh process asv
    starts for each benchmark, as long as ``setup`` does not create and then
    free large temporary data. Build such data in ``setup_cache`` instead,
    which runs in a separate process. Data that ``setup`` creates and keeps
    is fine.

    Both Linux and macOS report peak resident set size (RSS). macOS reports
    ``ru_maxrss`` in bytes, while Linux reports it in KiB. On macOS, pages
    held in the compressed-memory store are not included in this metric.
    """
    if sys.platform not in ('linux', 'darwin'):
        raise NotImplementedError('peak_added_bytes needs Linux or macOS')

    # not available on Windows
    import resource

    # With the assumption above, the peak so far is the current use.
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    func(*args)
    after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    scale = 1024 if sys.platform == 'linux' else 1
    return (after - before) * scale


class TrackMemoryTimeVOTableArrays:
    """Peak memory and time while parsing a table with an array column."""

    params = ['tabledata', 'binary', 'binary2']
    param_names = ['tabledata_format']
    unit = 'bytes'

    def setup_cache(self):
        # Runs in a separate process, so building the table and writing
        # the files does not count toward the peak memory measured below.
        table = Table(
            [
                ra_data[:MEDIUM_SIZE],
                dec_data[:MEDIUM_SIZE],
                spectrum_data[:MEDIUM_SIZE]
            ],
            names=['ra', 'dec', 'spectrum']
        )
        votable = from_table(table)
        votable.to_xml('arrays_tabledata.vot', tabledata_format='tabledata')
        votable.to_xml('arrays_binary.vot', tabledata_format='binary')
        votable.to_xml('arrays_binary2.vot', tabledata_format='binary2')

    def track_peak_memory_parse(self, tabledata_format):
        return peak_added_bytes(parse, f'arrays_{tabledata_format}.vot')

    def time_parse(self, tabledata_format):
        parse(f'arrays_{tabledata_format}.vot')
