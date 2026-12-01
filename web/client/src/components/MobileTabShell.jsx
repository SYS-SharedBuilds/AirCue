import React from 'react';
import AirCueLogo from './AirCueLogo.jsx';

const TABS = [
  { id: 'live_advisory', label: 'Diagnostics', icon: 'monitor_heart' },
  { id: 'voice_pa', label: 'Voice PA', icon: 'volume_up' },
  { id: 'timeline', label: 'Timeline', icon: 'history_edu' },
  { id: 'voice_studio', label: 'Benchmark', icon: 'analytics' },
];

export default function MobileTabShell({
  subtitle = 'Voice PA & Schedule',
  statusText = 'AirCue Active',
  activeTab = 'voice_pa',
  onSelectTab,
  onOpenSettings,
  lang = 'en',
  onToggleLang,
  children,
}) {
  return (
    <div className="bg-surface font-body-md text-on-surface antialiased flex flex-col min-h-screen">
      {/* Top App Bar */}
      <header className="fixed top-0 left-0 right-0 w-full z-50 bg-surface/90 backdrop-blur-xl shadow-[0_1px_8px_rgba(0,0,0,0.04)] pt-safe">
        <div className="h-20 px-gutter-mobile max-w-md mx-auto flex flex-col justify-center gap-space-xs">
          <div className="flex items-center justify-between gap-space-sm">
            <div className="flex items-center gap-space-sm min-w-0">
              <AirCueLogo className="h-8 w-8 object-contain shrink-0" />
              <div className="flex flex-col min-w-0">
                <span className="font-headline-sm text-headline-sm text-primary tracking-tight leading-none">
                  AirCue
                </span>
                <span className="font-label-sm text-label-sm text-on-surface-variant truncate">
                  {subtitle}
                </span>
              </div>
            </div>

            <div className="flex items-center gap-space-xs shrink-0">
              <button
                type="button"
                aria-label="Switch Language"
                onClick={() => onToggleLang?.(lang === 'en' ? 'hi' : 'en')}
                className="min-h-[44px] min-w-[44px] px-space-xs py-1 rounded-full bg-surface-container-high text-on-surface flex items-center justify-center font-label-sm text-label-sm tracking-wide transition-colors hover:bg-secondary-container"
              >
                {lang === 'en' ? 'EN / हिं' : 'हिं / EN'}
              </button>
              {onOpenSettings && (
                <button
                  type="button"
                  aria-label="Open Settings"
                  onClick={onOpenSettings}
                  className="min-h-[44px] min-w-[44px] rounded-full bg-surface-container-high text-on-surface flex items-center justify-center hover:bg-secondary-container transition-colors"
                >
                  <span className="material-symbols-outlined text-[20px]">settings</span>
                </button>
              )}
            </div>
          </div>

          <div className="flex items-center justify-between gap-space-sm">
            <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-primary-container text-on-primary font-label-sm text-label-sm tracking-wide max-w-full">
              <span className="w-2 h-2 rounded-full bg-tertiary-fixed animate-pulse shrink-0" />
              <span className="truncate">{statusText}</span>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 w-full max-w-md mx-auto pt-20 pb-28 px-gutter-mobile bg-surface">
        {children}
      </main>

      {/* Bottom Tab Bar */}
      <footer className="fixed bottom-0 left-0 right-0 w-full z-50 pb-safe bg-surface/90 backdrop-blur-xl shadow-[0_-2px_12px_rgba(0,0,0,0.05)]">
        <div className="px-gutter-mobile py-1 text-center bg-surface-container-low">
          <p className="font-label-sm text-label-sm text-on-surface-variant tracking-normal">
            Precautionary guidance, not a certified safety device.
          </p>
        </div>
        <nav className="flex items-center justify-around h-16 px-space-xs max-w-lg mx-auto">
          {TABS.map((tab) => {
            const isActive = tab.id === activeTab;
            return (
              <button
                key={tab.id}
                type="button"
                aria-current={isActive ? 'page' : undefined}
                onClick={() => onSelectTab?.(tab.id)}
                className={`flex flex-col items-center justify-center flex-1 min-h-[48px] py-1 px-1 transition-colors ${
                  isActive
                    ? 'text-primary font-bold bg-secondary-container/40 rounded-xl'
                    : 'text-on-surface-variant hover:text-primary'
                }`}
              >
                <span className="material-symbols-outlined text-[24px]">{tab.icon}</span>
                <span className="font-label-sm text-label-sm leading-tight text-center truncate max-w-full">
                  {tab.label}
                </span>
              </button>
            );
          })}
        </nav>
      </footer>
    </div>
  );
}
