"""Compare scanner evidence without treating two missing values as agreement."""
import math
import re

FIELDS = {'MANUFACTURER': 'Manufacturer', 'FIELD_STRENGTH': 'MagneticFieldStrength',
          'SCANNER_MODEL': 'ManufacturersModelName'}


def normalized(field, value):
    token = str(value if value is not None else '').strip().casefold()
    if token in {'', 'other', 'unknown', 'n/a', 'na', 'none'}:
        return ''
    if field == 'FIELD_STRENGTH':
        match = re.fullmatch(r'(\d+(?:\.\d+)?)\s*(?:t|tesla)?', token)
        if not match or not math.isfinite(float(match[1])) or float(match[1]) <= 0:
            raise ValueError('Invalid magnetic field strength')
        return format(float(match[1]), 'g')
    token = re.sub(r'[^a-z0-9]+', '', token)
    if field == 'MANUFACTURER':
        for vendor, variants in {'ge': ('ge', 'gemedicalsystems', 'gehealthcare', 'generalelectric'),
                                 'siemens': ('siemens', 'siemenshealthineers', 'siemenshealthcare'),
                                 'philips': ('philips', 'philipsmedicalsystems', 'philipshealthcare')}.items():
            if token in variants:
                return vendor
    return token


def comparison(left, right, field):
    a, b = (normalized(field, side.get(field)) for side in (left, right))
    return 'unknown' if not a or not b else 'match' if a == b else 'mismatch'


def slice_direction(header, meta, *, require_phase=True, require_slice=True):
    """Resolve the slice index order and reject contradictory acquisition axes."""
    directions = ('i', 'j', 'k', 'i-', 'j-', 'k-')
    freq, phase, axis = header.get_dim_info()
    ped = meta.get('PhaseEncodingDirection')
    if ped not in directions and (require_phase or ped not in (None, '')):
        raise ValueError('Phase encoding direction unverified')
    hint = meta.get('PhaseEncodingAxis')
    if hint not in (None, 'i', 'j', 'k'):
        raise ValueError('Invalid PhaseEncodingAxis')
    axes = {x for x in (phase, 'ijk'.index(ped[0]) if ped else None,
                        'ijk'.index(hint) if hint else None) if x is not None}
    if len(axes) > 1 or freq in axes:
        raise ValueError('NIfTI/JSON phase axis mismatch')
    declared = meta.get('SliceEncodingDirection')
    if declared is not None:
        if declared not in directions:
            raise ValueError('Invalid SliceEncodingDirection')
        if axis is not None and axis != 'ijk'.index(declared[0]):
            raise ValueError('NIfTI/JSON slice axis mismatch')
        axis = 'ijk'.index(declared[0])
    if axis is None:
        if not require_slice:
            return None
        raise ValueError('Slice axis unverified; no assumed k axis')
    if axis in axes or axis == freq:
        raise ValueError('Slice and in-plane encoding axes coincide.')
    return declared or 'ijk'[axis]


def verify_slice_timing(shape, meta, direction):
    axis = 'ijk'.index(direction[0])
    times = meta.get('SliceTiming')
    if (not isinstance(times, list) or len(times) != shape[axis]
            or any(type(t) not in (int, float) for t in times)):
        raise ValueError('SliceTiming count/type mismatch')
    if not all(0 <= t < meta['RepetitionTime'] for t in times):
        raise ValueError('SliceTiming outside TR')
