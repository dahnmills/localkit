<?php

namespace App\Helpers;

use Illuminate\Support\Facades\Log;
use Throwable;

/**
 * Diagnostic logging for the Purobot Crystal (T7) sand tray / NFC check.
 *
 * Writes to the `sandtray` log channel (storage/logs/sandtray-*.log) when
 * `localkit.sandtray_diagnostics` is enabled. Never throws: diagnostics
 * must not break device handling.
 */
class SandtrayDiagnostics
{
    public static function enabled(): bool
    {
        return (bool) config('localkit.sandtray_diagnostics', false);
    }

    public static function log(string $message, array $context = []): void
    {
        if (!self::enabled()) {
            return;
        }

        try {
            Log::channel('sandtray')->info($message, $context);
        } catch (Throwable) {
            // ignore - diagnostics only
        }
    }
}
