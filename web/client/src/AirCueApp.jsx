import React, { useState } from 'react';
import App from './App.jsx';
import OnboardingWelcomeScreen from './screens/mobile/OnboardingWelcomeScreen.jsx';
import OnboardingDeviceScreen from './screens/mobile/OnboardingDeviceScreen.jsx';
import OnboardingLocationScreen from './screens/mobile/OnboardingLocationScreen.jsx';
import OnboardingVoiceScreen from './screens/mobile/OnboardingVoiceScreen.jsx';
import OnboardingVoiceCloneScreen from './screens/mobile/OnboardingVoiceCloneScreen.jsx';
import OnboardingTestScreen from './screens/mobile/OnboardingTestScreen.jsx';
import OnboardingReadyScreen from './screens/mobile/OnboardingReadyScreen.jsx';
import MobileVoicePaScreen from './screens/mobile/MobileVoicePaScreen.jsx';
import MobileTimelineScreen from './screens/mobile/MobileTimelineScreen.jsx';
import MobileSettingsScreen from './screens/mobile/MobileSettingsScreen.jsx';
import MobileBenchmarkScreen from './screens/mobile/MobileBenchmarkScreen.jsx';
import MobileDiagnosticsScreen from './screens/mobile/MobileDiagnosticsScreen.jsx';

const SCREEN_LIST = [
  { id: 'onboarding_welcome', label: '0. Welcome' },
  { id: 'onboarding_device', label: '1. Device' },
  { id: 'onboarding_location', label: '2. Location' },
  { id: 'onboarding_voice', label: '3. Voice' },
  { id: 'onboarding_voice_clone', label: '3b. Clone' },
  { id: 'onboarding_test', label: '4. Test' },
  { id: 'onboarding_ready', label: '5. Ready' },
  { id: 'tab_voice_pa', label: 'Tab: Voice PA' },
  { id: 'tab_timeline', label: 'Tab: Timeline' },
  { id: 'mobile_settings', label: 'Settings' },
  { id: 'mobile_benchmark', label: 'LLM Benchmark' },
  { id: 'mobile_diagnostics', label: 'Diagnostics' },
];

export default function AirCueApp() {
  const initialMode =
    typeof window !== 'undefined' &&
    new URLSearchParams(window.location.search).get('mode') === 'workbench'
      ? 'workbench'
      : 'mobile';

  const [mode, setMode] = useState(initialMode);
  const [lang, setLang] = useState('en');
  const [mobileScreen, setMobileScreen] = useState('onboarding_welcome');
  const [showNavMenu, setShowNavMenu] = useState(false);

  const handleTabSelect = (tabId) => {
    if (tabId === 'voice_pa') setMobileScreen('tab_voice_pa');
    if (tabId === 'timeline') setMobileScreen('tab_timeline');
    if (tabId === 'voice_studio') setMobileScreen('mobile_benchmark');
    if (tabId === 'live_advisory') setMobileScreen('mobile_diagnostics');
  };

  if (mode === 'workbench') {
    return (
      <>
        <App />
        <button
          type="button"
          onClick={() => setMode('mobile')}
          className="fixed bottom-4 right-4 z-50 px-3 py-1.5 rounded-full bg-primary text-on-primary text-xs font-semibold shadow-lg hover:bg-primary-container transition-colors"
        >
          Switch to Mobile UI
        </button>
      </>
    );
  }

  return (
    <div className="min-h-screen bg-surface">
      {mobileScreen === 'onboarding_welcome' && (
        <OnboardingWelcomeScreen
          lang={lang}
          onToggleLang={setLang}
          onStartSetup={() => setMobileScreen('onboarding_device')}
          onAlreadySetup={() => setMobileScreen('tab_voice_pa')}
        />
      )}

      {mobileScreen === 'onboarding_device' && (
        <OnboardingDeviceScreen
          lang={lang}
          onToggleLang={setLang}
          onBack={() => setMobileScreen('onboarding_welcome')}
          onContinue={() => setMobileScreen('onboarding_location')}
        />
      )}

      {mobileScreen === 'onboarding_location' && (
        <OnboardingLocationScreen
          lang={lang}
          onToggleLang={setLang}
          onContinue={() => setMobileScreen('onboarding_voice')}
          onSaveDraft={() => setMobileScreen('onboarding_welcome')}
        />
      )}

      {mobileScreen === 'onboarding_voice' && (
        <OnboardingVoiceScreen
          lang={lang}
          onToggleLang={setLang}
          onBack={() => setMobileScreen('onboarding_location')}
          onContinue={(voiceMode) => {
            if (voiceMode === 'clone') {
              setMobileScreen('onboarding_voice_clone');
            } else {
              setMobileScreen('onboarding_test');
            }
          }}
        />
      )}

      {mobileScreen === 'onboarding_voice_clone' && (
        <OnboardingVoiceCloneScreen
          lang={lang}
          onToggleLang={setLang}
          onBack={() => setMobileScreen('onboarding_voice')}
          onContinue={() => setMobileScreen('onboarding_test')}
        />
      )}

      {mobileScreen === 'onboarding_test' && (
        <OnboardingTestScreen
          lang={lang}
          onToggleLang={setLang}
          onBackToVoice={() => setMobileScreen('onboarding_voice')}
          onComplete={() => setMobileScreen('onboarding_ready')}
        />
      )}

      {mobileScreen === 'onboarding_ready' && (
        <OnboardingReadyScreen
          lang={lang}
          onToggleLang={setLang}
          onBack={() => setMobileScreen('onboarding_test')}
          onEnterDashboard={() => setMobileScreen('tab_voice_pa')}
          onReviewSettings={() => setMobileScreen('mobile_settings')}
        />
      )}

      {mobileScreen === 'tab_voice_pa' && (
        <MobileVoicePaScreen
          lang={lang}
          onToggleLang={setLang}
          activeTab="voice_pa"
          onSelectTab={handleTabSelect}
          onOpenSettings={() => setMobileScreen('mobile_settings')}
        />
      )}

      {mobileScreen === 'tab_timeline' && (
        <MobileTimelineScreen
          lang={lang}
          onToggleLang={setLang}
          activeTab="timeline"
          onSelectTab={handleTabSelect}
          onOpenSettings={() => setMobileScreen('mobile_settings')}
        />
      )}

      {mobileScreen === 'mobile_settings' && (
        <MobileSettingsScreen
          lang={lang}
          onToggleLang={setLang}
          activeTab="timeline"
          onSelectTab={handleTabSelect}
          onEnrollVoice={() => setMobileScreen('onboarding_voice_clone')}
        />
      )}

      {mobileScreen === 'mobile_benchmark' && (
        <MobileBenchmarkScreen
          lang={lang}
          onToggleLang={setLang}
          activeTab="voice_studio"
          onSelectTab={handleTabSelect}
          onOpenSettings={() => setMobileScreen('mobile_settings')}
        />
      )}

      {mobileScreen === 'mobile_diagnostics' && (
        <MobileDiagnosticsScreen
          lang={lang}
          onToggleLang={setLang}
          activeTab="live_advisory"
          onSelectTab={handleTabSelect}
          onOpenSettings={() => setMobileScreen('mobile_settings')}
        />
      )}

      {/* Floating Screen & Workbench Switcher */}
      <div className="fixed bottom-20 right-3 z-50 flex flex-col items-end gap-2">
        {showNavMenu && (
          <div className="bg-surface-container-lowest/95 backdrop-blur-lg rounded-2xl shadow-xl p-2 flex flex-col gap-1 max-h-80 overflow-y-auto w-44">
            {SCREEN_LIST.map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => {
                  setMobileScreen(s.id);
                  setShowNavMenu(false);
                }}
                className={`text-left px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                  mobileScreen === s.id
                    ? 'bg-primary text-on-primary'
                    : 'text-on-surface hover:bg-surface-container'
                }`}
              >
                {s.label}
              </button>
            ))}
            <div className="h-px bg-surface-container-highest my-1" />
            <button
              type="button"
              onClick={() => {
                setShowNavMenu(false);
                setMode('workbench');
              }}
              className="text-left px-3 py-1.5 rounded-lg text-xs font-semibold text-primary hover:bg-surface-container"
            >
              Open Workbench
            </button>
          </div>
        )}

        <button
          type="button"
          onClick={() => setShowNavMenu((v) => !v)}
          className="px-3 py-1.5 rounded-full bg-inverse-surface/85 text-inverse-on-surface text-xs font-semibold shadow-md backdrop-blur hover:bg-inverse-surface transition-colors flex items-center gap-1"
        >
          <span className="material-symbols-outlined text-[15px]">apps</span>
          <span>Screens</span>
        </button>
      </div>
    </div>
  );
}
