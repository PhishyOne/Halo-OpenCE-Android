/* Synthetic Xbox cache body. No game data required. */
#include <assert.h>
#include <stdio.h>
#include "../../port/third_party/zlib/zlib_prefixed.h"
#include "../../port/linux/game/android_raw_map.h"

static unsigned char src[0x400000 + 97], dest[sizeof(src)];

static void check(long boundary)
{
    z_stream stream;
    int status;
    long tags = 0x800 + boundary - 0x22;
    memset(src, 77, sizeof(src));
    memcpy(src + boundary - 2, "sgat", 4);
    memset(&stream, 0, sizeof(stream));
    stream.next_in = src;
    stream.next_out = dest;
    do {
        if (!stream.avail_in) stream.avail_in = 0x20000;
        if (!stream.avail_out) stream.avail_out = 0x400000;
        status = android_raw_map_chunk(&stream, sizeof(src) + 0x800, tags, 64);
    } while (status == Z_OK);
    assert(status == Z_STREAM_END && stream.total_in == sizeof(src));
    assert(stream.total_out == sizeof(src) && !memcmp(src, dest, sizeof(src)));
    memset(&stream, 0, sizeof(stream));
    stream.next_in = src;
    stream.next_out = dest;
    stream.avail_in = stream.avail_out = sizeof(src);
    src[boundary] = 0;
    assert(android_raw_map_chunk(&stream, sizeof(src) + 0x800, tags, 64) == Z_DATA_ERROR);
    assert(android_raw_map_chunk(&stream, sizeof(src) + 0x800, tags, 12) == Z_DATA_ERROR);
}

int main(void)
{
    check(0x20000);
    check(0x400000);
    puts("Raw map read/write boundaries and invalid tags passed");
    return 0;
}
