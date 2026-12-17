#ifndef HALO_ANDROID_RAW_MAP_H
#define HALO_ANDROID_RAW_MAP_H
#include <string.h>

/* Some Xbox v5 caches are already expanded. Keep the same bounded reads
 * and writes as the inflater. Never fall back to raw after a zlib error. */
static int android_raw_map_chunk(z_stream *stream, long size, long tags, long tag_size)
{
    unsigned long offset = 0x800UL + stream->total_out;
    unsigned long amount = stream->avail_in < stream->avail_out ?
        stream->avail_in : stream->avail_out;
    unsigned long i;

    if (size < 0x824 || tags < 0x800 || tag_size < 0x24 ||
        tags > size - tag_size || offset >= (unsigned long)size || !amount)
        return Z_DATA_ERROR;
    if (amount > (unsigned long)size - offset)
        amount = (unsigned long)size - offset;
    /* The signature may straddle either a read or a write boundary. */
    for (i = 0; i < 4; i++) {
        unsigned long at = (unsigned long)tags + 0x20 + i;
        if (at >= offset && at < offset + amount && stream->next_in[at - offset] != "sgat"[i])
            return Z_DATA_ERROR;
    }
    memcpy(stream->next_out, stream->next_in, amount);
    stream->next_in += amount;
    stream->next_out += amount;
    stream->total_in += amount;
    stream->total_out += amount;
    stream->avail_in -= amount;
    stream->avail_out -= amount;
    return offset + amount == (unsigned long)size ? Z_STREAM_END : Z_OK;
}
#endif
