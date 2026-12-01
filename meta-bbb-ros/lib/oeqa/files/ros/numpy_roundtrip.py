"""Round-trip messages with NumPy array fields through their C extensions.

Fixed-size numeric arrays are numpy.ndarray in Python. Serializing converts
them to C through the NumPy C API in the generated *_s__rosidl_typesupport_c
module, and deserializing converts back. If that module was built against
NumPy headers for another architecture (meta-ros#1205), this fails: on
32-bit ARM, int64 arrays abort with
"Assertion `PyArray_TYPE(seq_field) == NPY_INT64' failed".

Usage: python3 numpy_roundtrip.py builtin   # sensor_msgs, unique_identifier_msgs
       python3 numpy_roundtrip.py numbers   # ros_sdk_interfaces (test fixture)
Prints "OK" and exits 0 on success.
"""
import struct
import sys

import numpy
from rclpy.serialization import deserialize_message, serialize_message


def roundtrip(msg, fields):
    """Serialize and deserialize msg; fields: [(name, dtype, values, fmt)]."""
    for name, dtype, values, _ in fields:
        setattr(msg, name, numpy.array(values, dtype=dtype))
        value = getattr(msg, name)
        assert isinstance(value, numpy.ndarray), (name, type(value))
        assert value.dtype == dtype, (name, value.dtype)

    data = serialize_message(msg)
    back = deserialize_message(data, type(msg))
    assert back == msg, (back, msg)
    for name, _, values, _ in fields:
        assert list(getattr(back, name)) == list(values), (name, getattr(back, name))
    return data[4:]  # CDR body after the encapsulation header


def check_builtin():
    from sensor_msgs.msg import Imu
    from unique_identifier_msgs.msg import UUID

    cov = [0.5 * i - 1.0 for i in range(9)]
    roundtrip(Imu(), [("orientation_covariance", numpy.float64, cov, None),
                      ("angular_velocity_covariance", numpy.float64, cov[::-1], None)])

    uuid = list(range(250, 256)) + list(range(10))
    body = roundtrip(UUID(), [("uuid", numpy.uint8, uuid, None)])
    assert body[:16] == bytes(uuid), body[:16].hex()


def check_numbers():
    from ros_sdk_interfaces.msg import Numbers

    msg = Numbers(label="numpy")
    doubles = [1.5, -2.25, 1e300]
    longs = [-(2 ** 62), 2 ** 40 + 7]
    ints = [-(2 ** 31), 2 ** 31 - 1]
    body = roundtrip(msg, [("doubles", numpy.float64, doubles, None),
                           ("longs", numpy.int64, longs, None),
                           ("ints", numpy.int32, ints, None)])
    # CDR little-endian: float64[3], int64[2], int32[2], then the string
    assert body[:24] == struct.pack("<3d", *doubles), body[:24].hex()
    assert body[24:40] == struct.pack("<2q", *longs), body[24:40].hex()
    assert body[40:48] == struct.pack("<2i", *ints), body[40:48].hex()


{"builtin": check_builtin, "numbers": check_numbers}[sys.argv[1]]()
print("OK")
