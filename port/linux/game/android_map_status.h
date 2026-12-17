#ifndef ANDROID_MAP_STATUS_H
#define ANDROID_MAP_STATUS_H
/* Android's game process exits separately from the launcher. Keep a tiny
 * local record so a load failure survives even if logcat rotates. */
void android_map_stage(const char *map, const char *stage);
void android_map_failed(void);
#endif
