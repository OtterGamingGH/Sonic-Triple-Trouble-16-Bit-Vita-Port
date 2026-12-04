#include <errno.h>
#include <reent.h>
#include <vitasdk.h>

#include "config.h"

extern unsigned int _newlib_heap_size_user __attribute__((weak));

static int _newlib_heap_memblock;
unsigned _newlib_heap_size;
static char *_newlib_heap_base, *_newlib_heap_end, *_newlib_heap_cur;
static SceKernelLwMutexWork _newlib_sbrk_mutex;

void * _sbrk_r(struct _reent *reent, ptrdiff_t incr)
{
	if (sceKernelLockLwMutex(&_newlib_sbrk_mutex, 1, 0) < 0)
		goto fail;
	if (!_newlib_heap_base || _newlib_heap_cur + incr >= _newlib_heap_end)
	{
		sceKernelUnlockLwMutex(&_newlib_sbrk_mutex, 1);
fail:
		reent->_errno = ENOMEM;
		return (void*) -1;
	}

	char *prev_heap_end = _newlib_heap_cur;
	_newlib_heap_cur += incr;

	sceKernelUnlockLwMutex(&_newlib_sbrk_mutex, 1);
	return (void*) prev_heap_end;
}

void _init_vita_heap(void)
{
	// Create a mutex to use inside _sbrk_r
	if (sceKernelCreateLwMutex(&_newlib_sbrk_mutex, "sbrk mutex", 0, 0, 0) < 0)
	{
		goto failure;
	}
	
	// Leave room in main memory for VitaGL's separate allocation pools.
	_newlib_heap_size = 192 * 1024 * 1024;
	char config[1024];
	SceUID fd = sceIoOpen(DATA_PATH "/game/yyl.cfg", SCE_O_RDONLY, 0);
	if (fd >= 0) {
		int size = sceIoRead(fd, config, sizeof(config) - 1);
		sceIoClose(fd);
		if (size > 0) {
			config[size] = '\0';
			if (sceClibStrstr(config, "maximizeNewlib=1"))
				_newlib_heap_size = 240 * 1024 * 1024;
		}
	}
	_newlib_heap_memblock = sceKernelAllocMemBlock("Newlib heap", SCE_KERNEL_MEMBLOCK_TYPE_USER_MAIN_RW, _newlib_heap_size, 0);
	if (_newlib_heap_memblock < 0)
	{
		goto failure;
	}
	if (sceKernelGetMemBlockBase(_newlib_heap_memblock, (void**)&_newlib_heap_base) < 0)
	{
		goto failure;
	}
	_newlib_heap_end = _newlib_heap_base + _newlib_heap_size;
	_newlib_heap_cur = _newlib_heap_base;

	return;
failure:
	_newlib_heap_memblock = 0;
	_newlib_heap_base = 0;
	_newlib_heap_cur = 0;
}

void _free_vita_heap(void)
{
	// Destroy the sbrk mutex
	sceKernelDeleteLwMutex(&_newlib_sbrk_mutex);

	// Free the heap memblock to avoid memory leakage.
	sceKernelFreeMemBlock(_newlib_heap_memblock);

	_newlib_heap_memblock = 0;
	_newlib_heap_base = 0;
	_newlib_heap_cur = 0;
}
