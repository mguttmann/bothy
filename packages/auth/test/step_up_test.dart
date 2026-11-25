// SPDX-License-Identifier: Apache-2.0

// Step-up after 08 6.2 and 14.3 and the repeat with the same Idempotency-Key (brief M4-09
// Design note 6).

import 'dart:async';
import 'dart:convert';

import 'package:api_client/api_client.dart';
import 'package:auth/auth.dart';
import 'package:dio/dio.dart';
import 'package:test/test.dart';

import 'support/fakes.dart';
import 'support/software_p256_signer.dart';

void main() {
  late Harness h;
  const challengeId = '0192f4a0-7b1c-7000-8000-0000000000c1';

  setUp(() async {
    h = Harness();
    await h.signIn();
    h.server.routes['POST /auth/step-up/challenge'] = (_) =>
        const FakeReply(200, {
          'challenge_id': challengeId,
          'challenge': 'Y2hhbGxlbmdl',
          'expires_at': '2026-10-15T10:05:00.000Z',
        });
    h.server.routes['POST /auth/step-up/device-key'] = (_) =>
        const FakeReply(200, {
          'step_up_at': '2026-10-15T10:00:00.000Z',
          'valid_until': '2026-10-15T10:05:00.000Z',
        });
  });

  // A write with an Idempotency-Key whose action needs step-up (revoking another device).
  Future<Response<Device>> revoke() =>
      h.session.api.getDevicesApi().revokeDevice(
        deviceId: h.deviceId,
        reasonBody: ReasonBody((b) => b..reason = 'lost'),
        extra: {
          idempotencyKeyExtra: '0192f4a0-7b1c-7000-8000-0000000000e1',
          stepUpPurposeExtra: 'Revoke the device of Sam',
        },
      );

  // AUD-PKG-R2-01/A1: the step-up's own requests carry the timeouts of the refresh.
  test('the challenge and the confirmation carry the timeouts of the '
      'refresh', () async {
    await h.session.stepUp.confirm(purposeText: 'Open the terminal');
    final own = [
      ...h.server.to('/auth/step-up/challenge'),
      ...h.server.to('/auth/step-up/device-key'),
    ];
    expect(own, hasLength(2));
    for (final r in own) {
      expect(r.connectTimeout, const Duration(seconds: 15), reason: r.path);
      expect(r.sendTimeout, const Duration(seconds: 15), reason: r.path);
      expect(r.receiveTimeout, const Duration(seconds: 15), reason: r.path);
    }
  });

  test(
    'step_up_required runs challenge, signature, confirmation and one repeat',
    () async {
      var calls = 0;
      h.server.routes['POST /devices/${h.deviceId}/revoke'] = (_) {
        calls++;
        return calls == 1
            ? FakeReply.problem(401, 'step_up_required')
            : FakeReply(200, deviceBody(h.deviceId, 'revoked'));
      };
      final res = await revoke();
      expect(res.data!.state, DeviceStateEnum.revoked);
      expect(h.server.requests.map((r) => r.path), [
        '/devices/${h.deviceId}/revoke',
        '/auth/step-up/challenge',
        '/auth/step-up/device-key',
        '/devices/${h.deviceId}/revoke',
      ]);
      final original = h.server.requests.first;
      final repeat = h.server.requests.last;
      expect(
        repeat.headers['idempotency-key'],
        '0192f4a0-7b1c-7000-8000-0000000000e1',
      );
      expect(
        repeat.headers['idempotency-key'],
        original.headers['idempotency-key'],
      );
      expect(repeat.body, original.body);
      expect(
        repeat.proof!.payload['jti'],
        isNot(original.proof!.payload['jti']),
      );
      expect(
        repeat.headers['authorization'],
        original.headers['authorization'],
      );
      expect(h.prompt.asked, ['Revoke the device of Sam']);
    },
  );

  test(
    'the JWS header is exactly {"alg":"ES256"} over challenge, sid and iat',
    () async {
      await h.session.stepUp.confirm(purposeText: 'Approve a device');
      final body = h.server.to('/auth/step-up/device-key').single.body! as Map;
      expect(body['challenge_id'], challengeId);
      final parts = (body['signature']! as String).split('.');
      expect(utf8.decode(b64Decode(parts[0])), '{"alg":"ES256"}');
      final payload =
          jsonDecode(utf8.decode(b64Decode(parts[1]))) as Map<String, Object?>;
      expect(payload, {
        'challenge': 'Y2hhbGxlbmdl',
        'sid': sessionId,
        'iat': h.clock.now().millisecondsSinceEpoch ~/ 1000,
      });
      final sig = b64Decode(parts[2]);
      expect(sig, hasLength(64));
      expect(
        h.stepUpKey.verify(utf8.encode('${parts[0]}.${parts[1]}'), sig),
        isTrue,
      );
      expect(
        h.dpopKey.verify(utf8.encode('${parts[0]}.${parts[1]}'), sig),
        isFalse,
      );
    },
  );

  test(
    'a cancelled prompt returns StepUpCancelled and confirms nothing',
    () async {
      h.prompt.answer = false;
      h.server.routes['POST /devices/${h.deviceId}/revoke'] = (_) =>
          FakeReply.problem(401, 'step_up_required');
      await expectLater(
        revoke(),
        throwsA(
          isA<DioException>().having(
            (e) => e.error,
            'error',
            isA<StepUpCancelled>(),
          ),
        ),
      );
      expect(h.server.to('/auth/step-up/device-key'), isEmpty);
      expect(h.stepUpKey.signCount, 0);
    },
  );

  group('a device without a step-up key (Windows, D-M4-11-2)', () {
    const passwordPath = '/auth/step-up/password';

    // An app without a passkey port; the passkey way of such a device has its own group.
    setUp(() async {
      h = Harness(withStepUpKey: false, withPasskeys: false);
      await h.signIn();
      h.server.routes['POST /auth/step-up/challenge'] = (_) =>
          const FakeReply(200, {
            'challenge_id': challengeId,
            'challenge': 'Y2hhbGxlbmdl',
            'expires_at': '2026-10-15T10:05:00.000Z',
          });
      h.server.routes['POST $passwordPath'] = (_) => const FakeReply(200, {
        'step_up_at': '2026-10-15T10:00:00.000Z',
        'valid_until': '2026-10-15T10:05:00.000Z',
      });
    });

    test(
      'a device without a step-up key confirms with password and TOTP',
      () async {
        h.prompt.passwordAnswers.add((
          password: 'correct horse',
          totpCode: ' 123456 ',
        ));
        await h.session.stepUp.confirm(purposeText: 'Assign the runner');
        expect(h.server.requests.map((r) => r.path), [
          '/auth/step-up/challenge',
          passwordPath,
        ]);
        final sent = h.server.to(passwordPath).single;
        expect(sent.body, {
          'challenge_id': challengeId,
          'password': 'correct horse',
          'totp_code': '123456',
        });
        expect(sent.headers.containsKey('x-console-request'), isFalse);
        expect(sent.headers['authorization'], startsWith('DPoP '));
        expect(h.prompt.askedPassword, [
          (purposeText: 'Assign the runner', rejected: false),
        ]);
        expect(h.prompt.asked, isEmpty);
        expect(h.server.to('/auth/step-up/device-key'), isEmpty);
      },
    );

    test(
      'step_up_required of an action repeats it after the password step-up',
      () async {
        h.prompt.passwordAnswers.add((
          password: 'correct horse',
          totpCode: '123456',
        ));
        var calls = 0;
        h.server.routes['POST /devices/${h.deviceId}/revoke'] = (_) {
          calls++;
          return calls == 1
              ? FakeReply.problem(401, 'step_up_required')
              : FakeReply(200, deviceBody(h.deviceId, 'revoked'));
        };
        final res = await revoke();
        expect(res.data!.state, DeviceStateEnum.revoked);
        expect(h.server.requests.map((r) => r.path), [
          '/devices/${h.deviceId}/revoke',
          '/auth/step-up/challenge',
          passwordPath,
          '/devices/${h.deviceId}/revoke',
        ]);
        expect(
          h.server.requests.last.headers['idempotency-key'],
          '0192f4a0-7b1c-7000-8000-0000000000e1',
        );
      },
    );

    test('cancelling the credentials prompt throws StepUpCancelled', () async {
      h.prompt.passwordAnswers.add(null);
      await expectLater(
        h.session.stepUp.confirm(purposeText: 'x'),
        throwsA(isA<StepUpCancelled>()),
      );
      expect(h.server.to(passwordPath), isEmpty);
      // The challenge is created only after the prompt, so it cannot expire while open.
      expect(h.server.to('/auth/step-up/challenge'), isEmpty);
    });

    test('a wrong password or code asks again with a new challenge until it is accepted', () async {
      h.prompt.passwordAnswers
        ..add((password: 'wrong', totpCode: '111111'))
        ..add((password: 'correct horse', totpCode: '222222'));
      var calls = 0;
      h.server.routes['POST $passwordPath'] = (_) {
        calls++;
        return calls == 1
            ? FakeReply.problem(401, 'step_up_required')
            : const FakeReply(200, {
                'step_up_at': '2026-10-15T10:00:00.000Z',
                'valid_until': '2026-10-15T10:05:00.000Z',
              });
      };
      await h.session.stepUp.confirm(purposeText: 'x');
      expect(h.server.to('/auth/step-up/challenge'), hasLength(2));
      expect(h.server.to(passwordPath), hasLength(2));
      expect(h.prompt.askedPassword.map((a) => a.rejected), [false, true]);
    });

    test('a wrong code and then a cancel throws StepUpCancelled', () async {
      h.prompt.passwordAnswers.add((password: 'wrong', totpCode: '111111'));
      h.server.routes['POST $passwordPath'] = (_) =>
          FakeReply.problem(401, 'step_up_required');
      await expectLater(
        h.session.stepUp.confirm(purposeText: 'x'),
        throwsA(isA<StepUpCancelled>()),
      );
      expect(h.server.to(passwordPath), hasLength(1));
      expect(h.prompt.askedPassword.map((a) => a.rejected), [false, true]);
    });

    test('403 step_up_not_possible from the password endpoint throws StepUpUnavailable', () async {
      h.prompt.passwordAnswers.add((password: 'pw', totpCode: '123456'));
      h.server.routes['POST $passwordPath'] = (_) =>
          FakeReply.problem(403, 'forbidden', reason: 'step_up_not_possible');
      await expectLater(
        h.session.stepUp.confirm(purposeText: 'x'),
        throwsA(isA<StepUpUnavailable>()),
      );
      expect(h.prompt.askedPassword, hasLength(1));
    });

    test('404 from the password endpoint (local passwords off) throws StepUpUnavailable', () async {
      h.prompt.passwordAnswers.add((password: 'pw', totpCode: '123456'));
      h.server.routes.remove('POST $passwordPath');
      await expectLater(
        h.session.stepUp.confirm(purposeText: 'x'),
        throwsA(isA<StepUpUnavailable>()),
      );
      expect(h.server.to(passwordPath), hasLength(1));
    });

    test(
      'a locked password path stops asking and hands the reason on',
      () async {
        // SEC-STEPUP-LOCKOUT: the server answers password_locked without counting; asking again
        // would only repeat it, so the person gets the reason instead of "not accepted".
        h.prompt.passwordAnswers
          ..add((password: 'correct horse', totpCode: '111111'))
          ..add((password: 'correct horse', totpCode: '222222'));
        h.server.routes['POST $passwordPath'] = (_) => FakeReply.problem(
          401,
          'step_up_required',
          reason: 'password_locked',
        );
        final error = await h.session.stepUp
            .confirm(purposeText: 'x')
            .then<Object?>((_) => null, onError: (Object e) => e);
        expect(error, isA<DioException>());
        final problem = ApiProblem.of(error!);
        expect(
          (problem?.code, problem?.reason),
          ('step_up_required', 'password_locked'),
        );
        expect(h.server.to(passwordPath), hasLength(1));
        expect(h.prompt.askedPassword, hasLength(1));
      },
    );

    test('an action whose password step-up is locked fails with the reason and is not repeated', () async {
      h.prompt.passwordAnswers.add((
        password: 'correct horse',
        totpCode: '123456',
      ));
      h.server.routes['POST /devices/${h.deviceId}/revoke'] = (_) =>
          FakeReply.problem(401, 'step_up_required');
      h.server.routes['POST $passwordPath'] = (_) =>
          FakeReply.problem(401, 'step_up_required', reason: 'password_locked');
      final error = await revoke().then<Object?>(
        (_) => null,
        onError: (Object e) => e,
      );
      expect(ApiProblem.of(error!)?.reason, 'password_locked');
      expect(h.server.requests.map((r) => r.path), [
        '/devices/${h.deviceId}/revoke',
        '/auth/step-up/challenge',
        passwordPath,
      ]);
    });

    test(
      'a password changed during the attempt asks again (nothing was counted)',
      () async {
        h.prompt.passwordAnswers
          ..add((password: 'old', totpCode: '111111'))
          ..add((password: 'new', totpCode: '222222'));
        var calls = 0;
        h.server.routes['POST $passwordPath'] = (_) {
          calls++;
          return calls == 1
              ? FakeReply.problem(
                  401,
                  'step_up_required',
                  reason: 'password_changed',
                )
              : const FakeReply(200, {
                  'step_up_at': '2026-10-15T10:00:00.000Z',
                  'valid_until': '2026-10-15T10:05:00.000Z',
                });
        };
        await h.session.stepUp.confirm(purposeText: 'x');
        expect(h.prompt.askedPassword.map((a) => a.rejected), [false, true]);
      },
    );

    test('a session revoked at the fail limit ends the step-up without asking again', () async {
      h.prompt.passwordAnswers
        ..add((password: 'wrong', totpCode: '111111'))
        ..add((password: 'wrong', totpCode: '222222'));
      h.server.routes['POST $passwordPath'] = (_) =>
          FakeReply.problem(401, 'session_revoked');
      await expectLater(
        h.session.stepUp.confirm(purposeText: 'x'),
        throwsA(isNot(isA<StepUpCancelled>())),
      );
      expect(h.server.to(passwordPath), hasLength(1));
      expect(h.prompt.askedPassword, hasLength(1));
    });
  });

  test('the fresh step-up of the terminal needs the step-up key and asks no password', () async {
    h = Harness(withStepUpKey: false, withPasskeys: false);
    await h.signIn();
    await expectLater(
      h.session.stepUp.confirmFresh(purposeText: 'Open the terminal'),
      throwsA(isA<StepUpUnavailable>()),
    );
    expect(h.prompt.askedPassword, isEmpty);
    expect(h.server.to('/auth/step-up/challenge'), isEmpty);
  });

  test('the fresh step-up with a step-up key signs like confirm', () async {
    await h.session.stepUp.confirmFresh(purposeText: 'Open the terminal');
    expect(h.prompt.asked, ['Open the terminal']);
    expect(h.server.to('/auth/step-up/device-key'), hasLength(1));
  });

  test('a device with a step-up key never asks for a password (iOS, Android, macOS)', () async {
    await h.session.stepUp.confirm(purposeText: 'Approve a device');
    expect(h.prompt.askedPassword, isEmpty);
    expect(h.prompt.asked, ['Approve a device']);
    expect(h.server.to('/auth/step-up/password'), isEmpty);
    expect(h.server.to('/auth/step-up/device-key'), hasLength(1));
  });

  test(
    'a cancelled OS confirmation in the signer is StepUpCancelled too',
    () async {
      h.stepUpKey.failWith = const StepUpCancelled();
      await expectLater(
        h.session.stepUp.confirm(purposeText: 'x'),
        throwsA(isA<StepUpCancelled>()),
      );
      expect(h.server.to('/auth/step-up/device-key'), isEmpty);
    },
  );

  test('a failure of the platform in the signer (a cancelled Touch ID) is '
      'StepUpCancelled, not a network error', () async {
    h.stepUpKey.failWith = StateError('user_cancelled');
    await expectLater(
      h.session.stepUp.confirm(purposeText: 'x'),
      throwsA(isA<StepUpCancelled>()),
    );
    expect(h.server.to('/auth/step-up/device-key'), isEmpty);
  });

  test('an error of the login layer from the signer passes as it is', () async {
    h.stepUpKey.failWith = const StepUpUnavailable();
    await expectLater(
      h.session.stepUp.confirm(purposeText: 'x'),
      throwsA(isA<StepUpUnavailable>()),
    );
  });

  test('the challenge is created after the prompt, so a slow answer does not '
      'send an expired one', () async {
    final challengesAtPrompt = <int>[];
    h.prompt.onAsk = (_) =>
        challengesAtPrompt.add(h.server.to('/auth/step-up/challenge').length);
    await h.session.stepUp.confirm(purposeText: 'Approve a device');
    expect(challengesAtPrompt, [0]);
    expect(h.server.to('/auth/step-up/challenge'), hasLength(1));
    expect(h.server.to('/auth/step-up/device-key'), hasLength(1));
  });

  test('a cancelled prompt creates no challenge', () async {
    h.prompt.answer = false;
    await expectLater(
      h.session.stepUp.confirm(purposeText: 'x'),
      throwsA(isA<StepUpCancelled>()),
    );
    expect(h.server.to('/auth/step-up/challenge'), isEmpty);
  });

  test('two requests that need a step-up at once share one prompt and one '
      'confirmation', () async {
    final gate = Completer<bool>();
    h.prompt.hold = gate;
    final calls = <String, int>{};
    for (final id in ['d1', 'd2']) {
      h.server.routes['POST /devices/$id/revoke'] = (_) {
        final n = calls[id] = (calls[id] ?? 0) + 1;
        return n == 1
            ? FakeReply.problem(401, 'step_up_required')
            : FakeReply(200, deviceBody(h.deviceId, 'revoked'));
      };
    }
    Future<Response<Device>> revokeOf(String id) =>
        h.session.api.getDevicesApi().revokeDevice(
          deviceId: id,
          reasonBody: ReasonBody((b) => b..reason = 'lost'),
          extra: {stepUpPurposeExtra: 'Revoke $id'},
        );
    final both = Future.wait([revokeOf('d1'), revokeOf('d2')]);
    await h.settle();
    gate.complete(true);
    await both;
    expect(h.prompt.asked, hasLength(1));
    expect(h.server.to('/auth/step-up/device-key'), hasLength(1));
    expect(calls, {'d1': 2, 'd2': 2});
  });

  test(
    'the fresh step-up of the terminal never joins a running step-up',
    () async {
      final gate = Completer<bool>();
      h.prompt.hold = gate;
      final normal = h.session.stepUp.confirm(purposeText: 'Approve a device');
      await h.settle();
      final fresh = h.session.stepUp.confirmFresh(
        purposeText: 'Open the terminal',
      );
      await h.settle();
      gate.complete(true);
      await Future.wait([normal, fresh]);
      expect(h.prompt.asked, ['Approve a device', 'Open the terminal']);
      expect(h.server.to('/auth/step-up/device-key'), hasLength(2));
    },
  );

  test('a client without the step-up interceptor keeps step_up_required after '
      'a nonce repeat (the terminal runs its own step-up)', () async {
    final terminalApi = createApiClient(
      baseUrl: serverUrl,
      traceContext: () => TraceContext(traceId: '1' * 32, sampled: false),
      readRetry: ReadRetryPolicy(
        base: Duration.zero,
        cap: Duration.zero,
        maxAttempts: 1,
      ),
      authInterceptors: [
        for (final i in h.session.interceptors)
          if (i is! StepUpInterceptor) i,
      ],
      adapter: h.server,
    );
    var calls = 0;
    h.server.routes['POST /devices/${h.deviceId}/revoke'] = (_) {
      calls++;
      return calls == 1
          ? FakeReply.problem(
              401,
              'use_dpop_nonce',
              headers: {'DPoP-Nonce': 'n-1'},
            )
          : FakeReply.problem(401, 'step_up_required');
    };
    await expectLater(
      terminalApi.getDevicesApi().revokeDevice(
        deviceId: h.deviceId,
        reasonBody: ReasonBody((b) => b..reason = 'lost'),
      ),
      throwsA(
        isA<DioException>().having(
          (e) => ApiProblem.of(e)?.code,
          'code',
          'step_up_required',
        ),
      ),
    );
    expect(calls, 2);
    expect(h.prompt.asked, isEmpty);
    expect(h.server.to('/auth/step-up/challenge'), isEmpty);
  });

  test(
    'a second step_up_required after confirmation is returned, never looped',
    () async {
      h.server.routes['POST /devices/${h.deviceId}/revoke'] = (_) =>
          FakeReply.problem(
            401,
            'step_up_required',
            reason: 'terminal_step_up_not_fresh',
          );
      await expectLater(
        revoke(),
        throwsA(
          isA<DioException>().having(
            (e) => ApiProblem.of(e)?.code,
            'code',
            'step_up_required',
          ),
        ),
      );
      expect(h.server.to('/devices/${h.deviceId}/revoke'), hasLength(2));
      expect(h.server.to('/auth/step-up/device-key'), hasLength(1));
    },
  );

  group(
    'a device without a step-up key with a passkey port (Windows Hello, V1-14)',
    () {
      const passkeyPath = '/auth/step-up/passkey';
      const passwordPath = '/auth/step-up/password';
      late int challenges;
      late bool withPasskey;

      setUp(() async {
        h = Harness(withStepUpKey: false);
        await h.signIn();
        challenges = 0;
        withPasskey = true;
        h.server.routes['POST /auth/step-up/challenge'] = (_) {
          challenges++;
          return FakeReply(200, {
            'challenge_id': '0192f4a0-7b1c-7000-8000-0000000000c$challenges',
            'challenge': 'Y2hhbGxlbmdl',
            if (withPasskey)
              'passkey_options': {
                'challenge': 'Y2hhbGxlbmdl$challenges',
                'rpId': 'chat.example.com',
                'userVerification': 'required',
              },
            'expires_at': '2026-10-15T10:05:00.000Z',
          });
        };
        h.server.routes['POST $passkeyPath'] = (_) => const FakeReply(200, {
          'step_up_at': '2026-10-15T10:00:00.000Z',
          'valid_until': '2026-10-15T10:05:00.000Z',
        });
        h.server.routes['POST $passwordPath'] = (_) => const FakeReply(200, {
          'step_up_at': '2026-10-15T10:00:00.000Z',
          'valid_until': '2026-10-15T10:05:00.000Z',
        });
      });

      test(
        'the fresh step-up of the terminal confirms with the passkey',
        () async {
          await h.session.stepUp.confirmFresh(purposeText: 'Open the terminal');
          expect(h.prompt.asked, ['Open the terminal']);
          expect(h.prompt.askedPassword, isEmpty);
          expect(h.server.requests.map((r) => r.path), [
            '/auth/step-up/challenge',
            '/auth/step-up/challenge',
            passkeyPath,
          ]);
          // The passkey signs the challenge created after the prompt.
          expect(h.passkeys.options.single['challenge'], 'Y2hhbGxlbmdl2');
          expect(h.server.to(passkeyPath).single.body, {
            'challenge_id': '0192f4a0-7b1c-7000-8000-0000000000c2',
            'credential': {'id': 'cred-1', 'type': 'public-key'},
          });
        },
      );

      test('without a passkey of the person the terminal ends with StepUpUnavailable', () async {
        withPasskey = false;
        await expectLater(
          h.session.stepUp.confirmFresh(purposeText: 'Open the terminal'),
          throwsA(isA<StepUpUnavailable>()),
        );
        expect(h.prompt.asked, isEmpty);
        expect(h.prompt.askedPassword, isEmpty);
        expect(h.server.to(passkeyPath), isEmpty);
      });

      test('a cancelled Windows Hello prompt is StepUpCancelled', () async {
        h.passkeys.assertionError = StateError('cancelled');
        await expectLater(
          h.session.stepUp.confirmFresh(purposeText: 'Open the terminal'),
          throwsA(isA<StepUpCancelled>()),
        );
        expect(h.server.to(passkeyPath), isEmpty);
        expect(h.prompt.askedPassword, isEmpty);
      });

      test('a passkey this device cannot give leaves the password for an ordinary step-up', () async {
        h.passkeys.assertionError = StateError('no credential on this device');
        h.prompt.passwordAnswers.add((
          password: 'correct horse',
          totpCode: '123456',
        ));
        await h.session.stepUp.confirm(purposeText: 'Assign the runner');
        expect(h.server.to(passkeyPath), isEmpty);
        expect(h.server.to(passwordPath), hasLength(1));
        expect(h.prompt.askedPassword.single.purposeText, 'Assign the runner');
      });

      test('a declined prompt creates no second challenge', () async {
        h.prompt.answer = false;
        await expectLater(
          h.session.stepUp.confirm(purposeText: 'Assign the runner'),
          throwsA(isA<StepUpCancelled>()),
        );
        expect(challenges, 1);
      });

      test(
        'an ordinary step-up takes the passkey, without one the password',
        () async {
          await h.session.stepUp.confirm(purposeText: 'Assign the runner');
          expect(h.server.to(passkeyPath), hasLength(1));
          expect(h.prompt.askedPassword, isEmpty);

          withPasskey = false;
          h.prompt.passwordAnswers.add((
            password: 'correct horse',
            totpCode: '123456',
          ));
          await h.session.stepUp.confirm(purposeText: 'Assign the runner');
          expect(h.server.to(passwordPath), hasLength(1));
          expect(h.server.to(passkeyPath), hasLength(1));
        },
      );

      test('a refused assertion is the answer of the server', () async {
        h.server.routes['POST $passkeyPath'] = (_) =>
            FakeReply.problem(401, 'step_up_required');
        await expectLater(
          h.session.stepUp.confirmFresh(purposeText: 'Open the terminal'),
          throwsA(
            isA<DioException>().having(
              (e) => ApiProblem.of(e)?.code,
              'code',
              'step_up_required',
            ),
          ),
        );
      });
    },
  );
}
