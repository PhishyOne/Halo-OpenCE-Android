#ifndef HUD_MOBILE_SCALE_H
#define HUD_MOBILE_SCALE_H

/* Keep scope pictures and warnings at their authored size. */
static float hud_mobile_reticle_scale(int reticle, int centered, float projection_scale)
{
#ifdef HALO_ANDROID
    if (reticle && centered) return projection_scale * .60f;
#else
    (void)reticle;
    (void)centered;
#endif
    return projection_scale;
}
#endif
