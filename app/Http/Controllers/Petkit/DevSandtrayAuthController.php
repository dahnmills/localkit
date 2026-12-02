<?php

namespace App\Http\Controllers\Petkit;

use App\Helpers\PetkitHeader;
use App\Helpers\SandtrayDiagnostics;
use App\Http\Controllers\Controller;
use App\Models\Device;
use Carbon\Carbon;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;

class DevSandtrayAuthController extends Controller
{
    public function __invoke(string $deviceType, Request $request)
    {
        $deviceId = PetkitHeader::petkitId($request->header('X-Device'));
        $device = Device::wherePetkitId($deviceId)->firstOrFail();

        $result = [
            'count' => 0,
            'installTime' => Carbon::now()->addDays(-1)->timestamp,
        ];

        // Record exactly what the firmware sends when it validates the tray,
        // so we can tell how it behaves with a missing / unreadable NFC tag.
        SandtrayDiagnostics::log('dev_sand_tray_auth', [
            'device_id' => $device->id,
            'petkit_id' => $deviceId,
            'device_type' => $deviceType,
            'method' => $request->method(),
            'query' => $request->query(),
            'body' => $request->getContent(),
            'x_device' => $request->header('X-Device'),
            'response' => $result,
        ]);

        return new JsonResponse([
            'result' => $result,
        ]);
    }
}
