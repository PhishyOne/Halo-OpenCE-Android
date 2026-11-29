/*
HOST_SDL.C

SDL3 on behalf of the guest (guest/runtime/guest_sdl.c). SDL objects are
64-bit pointers, which the guest cannot hold; it gets small handles into the
table here instead.

The guest calls these on its own threads, whose stacks (in guest memory) are
also the ones ART knows, so SDL may call into Java from them
(host_thread.c). SDL's audio thread is the exception: it has no guest stack,
so the audio callback is handed to a thread that has one.
*/

#include "host.h"

#include <SDL3/SDL.h>
#include <jni.h>
#include <pthread.h>
#include <string.h>
#include <stdio.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdatomic.h>
#include <stdint.h>


#define HANDLE_COUNT 256

enum handle_type
{
	_handle_free,
	_handle_window,
	_handle_context,
	_handle_gamepad,
	_handle_audio,
};

struct handle
{
	int type;
	void *object;
	/* an audio stream with a callback: its binding (below) */
	void *binding;
};

/* Only used during the dedicated local title preparation. */
extern int host_title_capture_mode;
extern int host_title_capture_requested(void);
extern void host_title_capture_present(int width, int height);

static struct handle handles[HANDLE_COUNT];
static pthread_mutex_t handle_lock = PTHREAD_MUTEX_INITIALIZER;

static uint32_t handle_new(int type, void *object)
{
	uint32_t index;

	if (!object)
		return 0;
	pthread_mutex_lock(&handle_lock);
	/* an object that already has a handle keeps it */
	for (index = 1; index < HANDLE_COUNT; index++)
	{
		if (handles[index].type == type && handles[index].object == object)
		{
			pthread_mutex_unlock(&handle_lock);
			return index;
		}
	}
	for (index = 1; index < HANDLE_COUNT; index++)
	{
		if (handles[index].type == _handle_free)
		{
			handles[index].type = type;
			handles[index].object = object;
			handles[index].binding = NULL;
			pthread_mutex_unlock(&handle_lock);
			return index;
		}
	}
	pthread_mutex_unlock(&handle_lock);
	host_logf(HOST_LOG_ERROR, "out of SDL handles");
	return 0;
}

static void *handle_get(uint32_t handle, int type)
{
	void *object = NULL;

	if (handle == 0 || handle >= HANDLE_COUNT)
		return NULL;
	pthread_mutex_lock(&handle_lock);
	if (handles[handle].type == type)
		object = handles[handle].object;
	pthread_mutex_unlock(&handle_lock);
	return object;
}

/* the object of a handle, which the handle no longer refers to; NULL when
there is none. *binding gets what handle_new's caller stored (audio) */
static void *handle_release(uint32_t handle, int type, void **binding)
{
	void *object = NULL;

	if (binding)
		*binding = NULL;
	if (handle == 0 || handle >= HANDLE_COUNT)
		return NULL;
	pthread_mutex_lock(&handle_lock);
	if (handles[handle].type == type)
	{
		object = handles[handle].object;
		if (binding)
			*binding = handles[handle].binding;
		handles[handle].type = _handle_free;
		handles[handle].object = NULL;
		handles[handle].binding = NULL;
	}
	pthread_mutex_unlock(&handle_lock);
	return object;
}

/* ---------- general */

int host_sdl_init(uint32_t flags)
{
	/* Keep transport/simulation alive when the surface is gone. */
    SDL_SetHint(SDL_HINT_ANDROID_BLOCK_ON_PAUSE, "0");
    return SDL_Init((SDL_InitFlags)flags);
}

int host_sdl_set_hint(const char *name, const char *value)
{
	return SDL_SetHint(name, value);
}

void host_sdl_get_error(char *buffer, uint32_t size)
{
	SDL_strlcpy(buffer, SDL_GetError(), size);
}

void host_sdl_scancode_name(int32_t scancode, char *buffer, uint32_t size)
{
	SDL_strlcpy(buffer, SDL_GetScancodeName((SDL_Scancode)scancode), size);
}

int32_t host_sdl_scancode_from_name(const char *name)
{
	return (int32_t)SDL_GetScancodeFromName(name);
}

int64_t host_sdl_ticks(void)
{
	return (int64_t)SDL_GetTicks();
}

int64_t host_sdl_thread_id(void)
{
	return (int64_t)SDL_GetCurrentThreadID();
}

/* ---------- video */

uint32_t host_sdl_create_window(const char *title, int width, int height, int64_t flags)
{
	return handle_new(_handle_window, SDL_CreateWindow(title, width, height, (SDL_WindowFlags)flags));
}

void host_sdl_window_size_in_pixels(uint32_t window, int *width, int *height)
{
	SDL_Window *object = handle_get(window, _handle_window);

	*width = 0;
	*height = 0;
	if (object)
		SDL_GetWindowSizeInPixels(object, width, height);
}

int host_sdl_set_relative_mouse(uint32_t window, int enabled)
{
	SDL_Window *object = handle_get(window, _handle_window);

	return object ? SDL_SetWindowRelativeMouseMode(object, enabled != 0) : 0;
}

int host_sdl_gl_set_attribute(int attribute, int value)
{
	return SDL_GL_SetAttribute((SDL_GLAttr)attribute, value);
}

uint32_t host_sdl_gl_create_context(uint32_t window)
{
	SDL_Window *object = handle_get(window, _handle_window);

	return object ? handle_new(_handle_context, SDL_GL_CreateContext(object)) : 0;
}

int host_sdl_gl_make_current(uint32_t window, uint32_t context)
{
	return SDL_GL_MakeCurrent(handle_get(window, _handle_window), handle_get(context, _handle_context));
}

int host_sdl_gl_set_swap_interval(int interval)
{
	return SDL_GL_SetSwapInterval(interval);
}

int host_sdl_gl_swap_window(uint32_t window)
{
	SDL_Window *object = handle_get(window, _handle_window);

	/* Drain lifecycle events before entering a swap, which would otherwise
     * wait for the Activity to resume. SDL restores the context on resume. */
    SDL_PumpEvents();
    if (!SDL_GL_GetCurrentContext()) return 1;
    /* Read the completed window framebuffer before EGL swaps/discards it.
     * Do not involve Android's compositor or its premultiplied alpha. */
    if (object && host_title_capture_mode && host_title_capture_requested())
    {
        int width = 0, height = 0;
        SDL_GetWindowSizeInPixels(object, &width, &height);
        host_title_capture_present(width, height);
    }
    return object ? SDL_GL_SwapWindow(object) : 0;
}

/* ---------- events */

int host_sdl_poll_event(void *event)
{
	SDL_Event host_event;

	if (!SDL_PollEvent(&host_event))
		return 0;
	/* the layouts agree except for the pointers of text, drop and user
	events, which the guest does not read */
	memcpy(event, &host_event, sizeof(host_event));
	return 1;
}

/* ---------- text input (Android's keyboard while a name is typed:
sdl_platform.c). What it types arrives as key events, which the guest reads;
its text events are not (their text is a pointer) */

int host_sdl_text_input(uint32_t window, int type)
{
	SDL_Window *object = handle_get(window, _handle_window);
	SDL_PropertiesID properties;

	if (!object)
		return 0;
	if (type < 0)
	{
		SDL_StopTextInput(object);
		return 0;
	}
	properties = SDL_CreateProperties();
	SDL_SetNumberProperty(properties, SDL_PROP_TEXTINPUT_TYPE_NUMBER, type);
	SDL_SetBooleanProperty(properties, SDL_PROP_TEXTINPUT_MULTILINE_BOOLEAN, false);
	SDL_SetBooleanProperty(properties, SDL_PROP_TEXTINPUT_AUTOCORRECT_BOOLEAN, false);
	SDL_StartTextInputWithProperties(object, properties);
	SDL_DestroyProperties(properties);
	return SDL_TextInputActive(object) ? 1 : 0;
}

/* ---------- gamepads */

int host_sdl_get_gamepads(uint32_t *ids, int capacity)
{
	int count = 0, index;
	SDL_JoystickID *list = SDL_GetGamepads(&count);

	if (!list)
		return 0;
	if (count > capacity)
		count = capacity;
	for (index = 0; index < count; index++)
		ids[index] = list[index];
	SDL_free(list);
	return count;
}

uint32_t host_sdl_open_gamepad(uint32_t id)
{
	SDL_Gamepad *gamepad = SDL_OpenGamepad((SDL_JoystickID)id);

	if (gamepad)
		host_logf(HOST_LOG_INFO, "gamepad %u: %s (type %d, %04x:%04x)", (unsigned)id, SDL_GetGamepadName(gamepad),
			(int)SDL_GetGamepadType(gamepad), SDL_GetGamepadVendor(gamepad), SDL_GetGamepadProduct(gamepad));
	return handle_new(_handle_gamepad, gamepad);
}

uint32_t host_sdl_gamepad_from_id(uint32_t id)
{
	return handle_new(_handle_gamepad, SDL_GetGamepadFromID((SDL_JoystickID)id));
}

/* (the event thread, when the controller goes: sdl_platform.c) */
void host_sdl_close_gamepad(uint32_t gamepad)
{
	SDL_Gamepad *object = handle_release(gamepad, _handle_gamepad, NULL);

	if (object)
		SDL_CloseGamepad(object);
}

int host_sdl_gamepad_axis(uint32_t gamepad, int axis)
{
	SDL_Gamepad *object = handle_get(gamepad, _handle_gamepad);

	return object ? SDL_GetGamepadAxis(object, (SDL_GamepadAxis)axis) : 0;
}

int host_sdl_gamepad_button(uint32_t gamepad, int button)
{
	SDL_Gamepad *object = handle_get(gamepad, _handle_gamepad);

	return object ? SDL_GetGamepadButton(object, (SDL_GamepadButton)button) : 0;
}

int host_sdl_gamepad_type(uint32_t gamepad)
{
	SDL_Gamepad *object = handle_get(gamepad, _handle_gamepad);

	return object ? SDL_GetGamepadType(object) : SDL_GAMEPAD_TYPE_UNKNOWN;
}

int host_sdl_rumble_gamepad(uint32_t gamepad, uint32_t low, uint32_t high, uint32_t milliseconds)
{
	SDL_Gamepad *object = handle_get(gamepad, _handle_gamepad);

	return object ? SDL_RumbleGamepad(object, (Uint16)low, (Uint16)high, milliseconds) : 0;
}

/* Capture only the original local game mixer during a dedicated title
 * launch. No microphone, screen recorder or normal gameplay recording. */
#define TITLE_RATE 48000
#define TITLE_SECONDS 60
#define TITLE_MAX_SAMPLES (TITLE_RATE * 2 * TITLE_SECONDS)
static pthread_mutex_t title_audio_lock = PTHREAD_MUTEX_INITIALIZER;
static FILE *title_audio_file;
static _Atomic int title_audio_recording;
static int title_audio_started, title_audio_error, title_audio_samples, title_audio_audible;

static void title_wave_u16(unsigned char *header, int at, uint16_t n)
{
	header[at] = (unsigned char)n;
	header[at + 1] = (unsigned char)(n >> 8);
}

static void title_wave_u32(unsigned char *header, int at, uint32_t n)
{
	int i;
	for (i = 0; i < 4; i++) header[at + i] = (unsigned char)(n >> (8 * i));
}

/* The guest reaches this only when the real title looping-sound tag exists. */
void host_android_title_ready(void)
{
	JNIEnv *env;
	jobject activity;
	jclass type;
	jmethodID method;
	int ready = 0, fd;
	char path[768];
	const char *root;
	unsigned char header[44] = {0};
	if (!host_title_capture_mode) return;
	pthread_mutex_lock(&title_audio_lock);
	if (title_audio_started) { pthread_mutex_unlock(&title_audio_lock); return; }
	title_audio_started = 1;
	root = SDL_GetAndroidInternalStoragePath();
	if (root && snprintf(path, sizeof(path), "%s/title-backdrop-v1.pending/audio.wav", root) < (int)sizeof(path))
	{
		fd = open(path, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0600);
		if (fd >= 0)
		{
			title_audio_file = fdopen(fd, "wb");
			if (!title_audio_file) close(fd);
		}
		if (title_audio_file && fwrite(header, 1, sizeof(header), title_audio_file) == sizeof(header))
		{
			atomic_store(&title_audio_recording, 1);
			ready = 1;
		}
	}
	pthread_mutex_unlock(&title_audio_lock);
	env = (JNIEnv *)SDL_GetAndroidJNIEnv();
	if (!env) return;
	activity = (jobject)SDL_GetAndroidActivity();
	if (!activity) return;
	type = (*env)->GetObjectClass(env, activity);
	if (type)
	{
		method = (*env)->GetMethodID(env, type, "onNativeTitleReady", "(Z)V");
		if (method) (*env)->CallVoidMethod(env, activity, method, (jboolean)ready);
		(*env)->DeleteLocalRef(env, type);
	}
	if ((*env)->ExceptionCheck(env)) (*env)->ExceptionClear(env);
	(*env)->DeleteLocalRef(env, activity);
}

static void title_record_mix(const SDL_AudioSpec *spec, const void *bytes, int length)
{
	int count, i;
	const float *samples = bytes;
	int16_t converted[1024];
	if (!atomic_load(&title_audio_recording)) return;
	if (spec->format != SDL_AUDIO_F32 || spec->channels != 2 || spec->freq != TITLE_RATE ||
		length <= 0 || length % (int)(sizeof(float) * 2)) return;
	pthread_mutex_lock(&title_audio_lock);
	if (!title_audio_file || title_audio_error || !atomic_load(&title_audio_recording))
	{
		pthread_mutex_unlock(&title_audio_lock); return;
	}
	count = length / (int)sizeof(float);
	if (count > TITLE_MAX_SAMPLES - title_audio_samples)
		count = TITLE_MAX_SAMPLES - title_audio_samples;
	while (count > 0)
	{
		int n = count > (int)(sizeof(converted) / sizeof(converted[0])) ?
			(int)(sizeof(converted) / sizeof(converted[0])) : count;
		for (i = 0; i < n; i++)
		{
			float x = samples[i];
			if (!(x >= -1.0f && x <= 1.0f))
				x = x > 1.0f ? 1.0f : x < -1.0f ? -1.0f : 0.0f;
			converted[i] = (int16_t)(x * 32767.0f);
			if (converted[i] > 32 || converted[i] < -32) title_audio_audible++;
		}
		if (fwrite(converted, sizeof(converted[0]), (size_t)n, title_audio_file) != (size_t)n)
		{
			title_audio_error = 1; break;
		}
		title_audio_samples += n;
		samples += n;
		count -= n;
	}
	if (title_audio_error || title_audio_samples >= TITLE_MAX_SAMPLES)
		atomic_store(&title_audio_recording, 0);
	pthread_mutex_unlock(&title_audio_lock);
}

/* Diagnostic duration even if the visual capture fails. Not evidence
 * that the recorded samples are audible. */
JNIEXPORT jint JNICALL Java_com_halo_decomp_HaloActivity_titleAudioDuration(
    JNIEnv *env, jobject activity)
{
    int duration;
    (void)env; (void)activity;
    if (!host_title_capture_mode) return 0;
    pthread_mutex_lock(&title_audio_lock);
    duration = title_audio_samples / (TITLE_RATE * 2 / 1000);
    pthread_mutex_unlock(&title_audio_lock);
    return (jint)duration;
}

/* Return the verified duration in milliseconds, or zero for a failed,
 * incomplete or silent title clip. Java atomically commits the full cache. */
JNIEXPORT jint JNICALL Java_com_halo_decomp_HaloActivity_finishTitleAudio(
	JNIEnv *env, jobject activity, jboolean keep)
{
	int result = 0;
	unsigned char header[44] = {0};
	uint32_t bytes;
	(void)env; (void)activity;
	if (!host_title_capture_mode) return 0;
	pthread_mutex_lock(&title_audio_lock);
	atomic_store(&title_audio_recording, 0);
	if (title_audio_file)
	{
		if (keep && !title_audio_error && title_audio_samples >= TITLE_RATE * 2 * 55 &&
			title_audio_audible >= TITLE_RATE * 2)
		{
			bytes = (uint32_t)title_audio_samples * 2;
			memcpy(header, "RIFF", 4); title_wave_u32(header, 4, 36 + bytes);
			memcpy(header + 8, "WAVEfmt ", 8); title_wave_u32(header, 16, 16);
			title_wave_u16(header, 20, 1); title_wave_u16(header, 22, 2);
			title_wave_u32(header, 24, TITLE_RATE); title_wave_u32(header, 28, TITLE_RATE * 4);
			title_wave_u16(header, 32, 4); title_wave_u16(header, 34, 16);
			memcpy(header + 36, "data", 4); title_wave_u32(header, 40, bytes);
			if (!fseek(title_audio_file, 0, SEEK_SET) &&
				fwrite(header, 1, sizeof(header), title_audio_file) == sizeof(header) &&
				!fflush(title_audio_file) && !fsync(fileno(title_audio_file)))
				result = title_audio_samples / (TITLE_RATE * 2 / 1000);
		}
		if (fclose(title_audio_file)) result = 0;
		title_audio_file = NULL;
	}
	pthread_mutex_unlock(&title_audio_lock);
	return (jint)result;
}

/* ---------- audio */

/* SDL calls audio_callback on its own audio thread, which cannot run guest
code; it passes each request to the stream's thread (audio_thread), which
can, and waits for it to be done. SDL holds the stream's lock throughout, so
the audio the guest puts into the stream meanwhile (from audio_thread) is
kept in the binding's buffer instead, and put in by audio_callback once the
guest is done: audio_thread putting it in itself would wait for the lock
forever */
struct audio_binding
{
	uint32_t handle;
	uint32_t callback;
	uint32_t userdata;
	pthread_mutex_t lock;
	pthread_cond_t requested;
	pthread_cond_t done;
	int pending;
	/* the stream is destroyed: the thread frees the binding and ends */
	int quit;
	int additional;
	int total;
	unsigned char *buffer;
	int buffer_length;
	int buffer_size;
	SDL_AudioSpec spec;
};

/* the binding whose callback this thread is running, if any */
static __thread struct audio_binding *calling_back;

static void *audio_thread(void *context)
{
	struct audio_binding *binding = context;

	pthread_mutex_lock(&binding->lock);
	for (;;)
	{
		int additional, total;

		while (!binding->pending && !binding->quit)
			pthread_cond_wait(&binding->requested, &binding->lock);
		if (binding->quit)
			break;
		additional = binding->additional;
		total = binding->total;
		pthread_mutex_unlock(&binding->lock);
		calling_back = binding;
		host_call_guest(binding->callback, binding->userdata, binding->handle, (uint32_t)additional, (uint32_t)total);
		calling_back = NULL;
		pthread_mutex_lock(&binding->lock);
		binding->pending = 0;
		pthread_cond_signal(&binding->done);
	}
	pthread_mutex_unlock(&binding->lock);
	pthread_cond_destroy(&binding->done);
	pthread_cond_destroy(&binding->requested);
	pthread_mutex_destroy(&binding->lock);
	SDL_free(binding->buffer);
	SDL_free(binding);
	return NULL;
}

static void SDLCALL audio_callback(void *userdata, SDL_AudioStream *stream, int additional, int total)
{
	struct audio_binding *binding = userdata;

	pthread_mutex_lock(&binding->lock);
	binding->additional = additional;
	binding->total = total;
	binding->pending = 1;
	pthread_cond_signal(&binding->requested);
	while (binding->pending)
		pthread_cond_wait(&binding->done, &binding->lock);
	pthread_mutex_unlock(&binding->lock);
	if (binding->buffer_length)
	{
		title_record_mix(&binding->spec, binding->buffer, binding->buffer_length);
		SDL_PutAudioStreamData(stream, binding->buffer, binding->buffer_length);
		binding->buffer_length = 0;
	}
}

/* audio the guest puts into its stream during the stream's callback, for
audio_callback to put in; 1 on success */
static int audio_keep(struct audio_binding *binding, const void *data, int length)
{
	if (length < 0)
		return 0;
	if (binding->buffer_length + length > binding->buffer_size)
	{
		int size = (binding->buffer_length + length) * 2;
		unsigned char *buffer = SDL_realloc(binding->buffer, (size_t)size);

		if (!buffer)
			return 0;
		binding->buffer = buffer;
		binding->buffer_size = size;
	}
	memcpy(binding->buffer + binding->buffer_length, data, (size_t)length);
	binding->buffer_length += length;
	return 1;
}

uint32_t host_sdl_open_audio_stream(uint32_t device, const void *spec, uint32_t callback, uint32_t userdata)
{
	struct audio_binding *binding;
	SDL_AudioStream *stream;

	/* (one without a callback, the microphone's, which the guest reads:
	nothing to bind) */
	if (!callback)
	{
		stream = SDL_OpenAudioDeviceStream((SDL_AudioDeviceID)device, spec, NULL, NULL);
		return stream ? handle_new(_handle_audio, stream) : 0;
	}
	binding = SDL_calloc(1, sizeof(*binding));
	if (!binding)
		return 0;
	binding->callback = callback;
	binding->userdata = userdata;
	if (spec) binding->spec = *(const SDL_AudioSpec *)spec;
	pthread_mutex_init(&binding->lock, NULL);
	pthread_cond_init(&binding->requested, NULL);
	pthread_cond_init(&binding->done, NULL);
	stream = SDL_OpenAudioDeviceStream((SDL_AudioDeviceID)device, spec,
		callback ? audio_callback : NULL, binding);
	if (!stream)
	{
		SDL_free(binding);
		return 0;
	}
	/* the device starts paused, so no callback can run before this */
	binding->handle = handle_new(_handle_audio, stream);
	if (!binding->handle)
	{
		SDL_DestroyAudioStream(stream);
		pthread_cond_destroy(&binding->done);
		pthread_cond_destroy(&binding->requested);
		pthread_mutex_destroy(&binding->lock);
		SDL_free(binding);
		return 0;
	}
	pthread_mutex_lock(&handle_lock);
	handles[binding->handle].binding = binding;
	pthread_mutex_unlock(&handle_lock);
	if (host_native_thread_create(audio_thread, binding, 256 * 1024) != 0)
		host_fatal("cannot start the audio thread");
	return binding->handle;
}

int host_sdl_put_audio_stream_data(uint32_t stream, const void *data, int length)
{
	SDL_AudioStream *object = handle_get(stream, _handle_audio);

	if (!object)
		return 0;
	if (calling_back && calling_back->handle == stream)
		return audio_keep(calling_back, data, length);
	return SDL_PutAudioStreamData(object, data, length);
}

int host_sdl_resume_audio_stream_device(uint32_t stream)
{
	SDL_AudioStream *object = handle_get(stream, _handle_audio);

	return object ? SDL_ResumeAudioStreamDevice(object) : 0;
}

/* (voice chat's microphone: port/linux/src/voice_audio.c) */
int host_sdl_get_audio_stream_data(uint32_t stream, void *data, int length)
{
	SDL_AudioStream *object = handle_get(stream, _handle_audio);

	return object ? SDL_GetAudioStreamData(object, data, length) : -1;
}

int host_sdl_get_audio_stream_available(uint32_t stream)
{
	SDL_AudioStream *object = handle_get(stream, _handle_audio);

	return object ? SDL_GetAudioStreamAvailable(object) : -1;
}

/* (a stream with a callback has a thread the guest's callbacks run on:
once no callback can run any more, it is told to end, and frees the
binding and its stack as it goes) */
void host_sdl_destroy_audio_stream(uint32_t stream)
{
	void *context;
	SDL_AudioStream *object = handle_release(stream, _handle_audio, &context);
	struct audio_binding *binding = context;

	if (!object)
		return;
	/* (returns once a callback that is running has finished) */
	SDL_DestroyAudioStream(object);
	if (binding)
	{
		pthread_mutex_lock(&binding->lock);
		binding->quit = 1;
		pthread_cond_signal(&binding->requested);
		pthread_mutex_unlock(&binding->lock);
	}
}

/* ---------- the clipboard (internet play's invite links) */

int host_sdl_set_clipboard_text(const char *text)
{
	return SDL_SetClipboardText(text) ? 1 : 0;
}

void host_sdl_get_clipboard_text(char *buffer, uint32_t size)
{
	char *text = SDL_GetClipboardText();

	SDL_strlcpy(buffer, text ? text : "", size);
	SDL_free(text);
}

int host_sdl_open_url(const char *url)
{
	return SDL_OpenURL(url) ? 1 : 0;
}

int host_sdl_show_toast(const char *message, int duration, int gravity, int x, int y)
{
	return SDL_ShowAndroidToast(message, duration, gravity, x, y) ? 1 : 0;
}

/* Called only by the local game's validated HUD award presentation, not by
 * remote packets. Use SDL's JNI environment on this thread and a *local*
 * Activity reference. Java queues bundled sample playback on Android's UI
 * thread. No downloaded audio or copyrighted Halo announcer tags. */
static int host_android_callout(char const *method, int value)
{
	JNIEnv *env;
	jobject activity;
	jclass activity_class;
	jmethodID announce;
	int delivered = 0;

	env = (JNIEnv *)SDL_GetAndroidJNIEnv();
	if (!env)
		return 0;
	activity = (jobject)SDL_GetAndroidActivity();
	if (!activity)
		return 0;
	activity_class = (*env)->GetObjectClass(env, activity);
	if (activity_class)
	{
		announce = (*env)->GetMethodID(env, activity_class, method, "(I)V");
		if (announce)
		{
			(*env)->CallVoidMethod(env, activity, announce, (jint)value);
			delivered = !(*env)->ExceptionCheck(env);
		}
		(*env)->DeleteLocalRef(env, activity_class);
	}
	if ((*env)->ExceptionCheck(env))
		(*env)->ExceptionClear(env);
	(*env)->DeleteLocalRef(env, activity);
	return delivered;
}

int host_android_announce_killstreak(int award)
{
    if (award != 3 && award != 5 && award != 14) return 0;
    return host_android_callout("announceKillstreak",award);
}

/* 0 planted, 1 attackers win, 2 defenders win, 3..5 start, 6 defused.
 * Called for host-owned
 * Bomb Run state transitions on each phone, including eliminated players. */
int host_android_announce_bomb(int event)
{
    if (event<0 || event>6) return 0;
    return host_android_callout("announceBomb",event);
}

/* ---------- a message for the player (a host of another network version) */

int host_sdl_show_simple_message_box(uint32_t flags, const char *title, const char *message)
{
	return SDL_ShowSimpleMessageBox((SDL_MessageBoxFlags)flags, title, message, NULL) ? 1 : 0;
}

/* ---------- a question for the player (the mods at startup: port_mods.c) */

int host_sdl_show_message_box(uint32_t flags, const char *title, const char *message, int default_index,
	const char *button0, const char *button1, const char *button2)
{
	const char *labels[3] = { button0, button1, button2 };
	SDL_MessageBoxButtonData buttons[3];
	SDL_MessageBoxData question;
	int count = 0;
	int answer = -1;
	int index;

	for (index = 0; index < 3; index++)
	{
		if (!labels[index])
			continue;
		buttons[count].flags = index == default_index ?
			SDL_MESSAGEBOX_BUTTON_RETURNKEY_DEFAULT | SDL_MESSAGEBOX_BUTTON_ESCAPEKEY_DEFAULT : 0;
		buttons[count].buttonID = index;
		buttons[count].text = labels[index];
		count++;
	}
	question.flags = (SDL_MessageBoxFlags)flags;
	question.window = NULL;
	question.title = title;
	question.message = message;
	question.numbuttons = count;
	question.buttons = buttons;
	question.colorScheme = NULL;
	return SDL_ShowMessageBox(&question, &answer) ? answer : -1;
}
