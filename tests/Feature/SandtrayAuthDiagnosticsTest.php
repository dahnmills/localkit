<?php

namespace Tests\Feature;

use App\Helpers\SandtrayDiagnostics;
use Illuminate\Support\Facades\Log;
use Tests\TestCase;

class SandtrayAuthDiagnosticsTest extends TestCase
{
    public function test_logs_to_sandtray_channel_when_enabled(): void
    {
        config(['localkit.sandtray_diagnostics' => true]);

        $channel = \Mockery::mock();
        $channel->shouldReceive('info')->once()->with('dev_sand_tray_auth', ['petkit_id' => '123']);
        Log::shouldReceive('channel')->once()->with('sandtray')->andReturn($channel);

        SandtrayDiagnostics::log('dev_sand_tray_auth', ['petkit_id' => '123']);
    }

    public function test_does_nothing_when_disabled(): void
    {
        config(['localkit.sandtray_diagnostics' => false]);

        Log::shouldReceive('channel')->never();

        SandtrayDiagnostics::log('dev_sand_tray_auth', ['petkit_id' => '123']);
    }

    public function test_never_throws(): void
    {
        config(['localkit.sandtray_diagnostics' => true]);

        Log::shouldReceive('channel')->andThrow(new \RuntimeException('disk full'));

        SandtrayDiagnostics::log('dev_sand_tray_auth');

        $this->assertTrue(true);
    }

    public function test_sandtray_channel_is_configured(): void
    {
        $this->assertSame('daily', config('logging.channels.sandtray.driver'));
        $this->assertStringEndsWith('logs/sandtray.log', config('logging.channels.sandtray.path'));
    }
}
