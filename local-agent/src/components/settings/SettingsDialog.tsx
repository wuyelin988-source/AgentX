import { useState } from 'react'
import { X } from 'lucide-react'
import { GeneralSection } from './sections/GeneralSection'
import { ModelConfigSection } from './sections/ModelConfigSection'
import { ApiKeySection } from './sections/ApiKeySection'
import { ProfileSection } from './sections/ProfileSection'
import { MemorySection } from './sections/MemorySection'
import { ChannelsSection } from './sections/ChannelsSection'
import { DiagnosticsSection } from './sections/DiagnosticsSection'
import { DataPrivacySection } from './sections/DataPrivacySection'
import { FeedbackSection } from './sections/FeedbackSection'
import { AboutSection } from './sections/AboutSection'
import { PointsSection } from './sections/PointsSection'
import { SETTINGS_TABS } from './sections/SETTINGS_TABS'

interface Props {
  open: boolean
  onClose: () => void
}

export function SettingsDialog({ open, onClose }: Props) {
  const [activeTab, setActiveTab] = useState('general')

  if (!open) return null

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/40 backdrop-blur-sm">
      <div className="flex h-[85vh] w-[90vw] max-w-6xl overflow-hidden rounded-2xl bg-white shadow-2xl dark:bg-gray-900">
        {/* Left sidebar tabs */}
        <div className="flex w-48 flex-col border-r border-gray-100 bg-gray-50/80 p-3 dark:border-gray-800 dark:bg-gray-950/80">
          <div className="mb-4 flex items-center justify-between px-2">
            <h2 className="text-sm font-semibold text-gray-800 dark:text-gray-200">设置</h2>
            <button onClick={onClose} className="rounded-lg p-1.5 text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-800">
              <X className="h-4 w-4" />
            </button>
          </div>
          <nav className="flex flex-col gap-1">
            {SETTINGS_TABS.map((tab) => {
              const Icon = tab.icon
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm transition-colors ${
                    activeTab === tab.id
                      ? 'bg-white font-medium text-gray-900 shadow-sm dark:bg-gray-800 dark:text-gray-100'
                      : 'text-gray-500 hover:bg-white/50 dark:text-gray-400 dark:hover:bg-gray-800/50'
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  <span>{tab.label}</span>
                </button>
              )
            })}
          </nav>
        </div>

        {/* Right content area */}
        <div className="flex-1 overflow-y-auto p-6">
          {activeTab === 'general' && <GeneralSection />}
          {activeTab === 'models' && <ModelConfigSection />}
          {activeTab === 'api-keys' && <ApiKeySection />}
          {activeTab === 'profile' && <ProfileSection />}
          {activeTab === 'memory' && <MemorySection />}
          {activeTab === 'channels' && <ChannelsSection />}
          {activeTab === 'diagnostics' && <DiagnosticsSection />}
          {activeTab === 'privacy' && <DataPrivacySection />}
          {activeTab === 'feedback' && <FeedbackSection />}
          {activeTab === 'about' && <AboutSection />}
          {activeTab === 'points' && <PointsSection />}
        </div>
      </div>
    </div>
  )
}


export default SettingsDialog
