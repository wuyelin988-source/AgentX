import { useState, useCallback } from 'react'
import { getBackendUrl } from '@/lib/api'
import { Play, Loader2, Copy, RotateCcw, Terminal } from 'lucide-react'

const TEMPLATE = `// Node.js 代码执行
const fs = require('fs');
const path = require('path');

function main() {
  const msg = 'Hello from Agent X!';
  console.log(msg);
  
  // 示例: 列出当前目录
  const files = fs.readdirSync('.');
  console.log('Files:', files.slice(0, 5).join(', '));
  
  return { message: msg, fileCount: files.length };
}

const result = main();
console.log('Result:', JSON.stringify(result));
`

export function NodeExecPanel() {
  const [code, setCode] = useState(TEMPLATE)
  const [output, setOutput] = useState('')
  const [loading, setLoading] = useState(false)
  const [timeout, setTimeout_] = useState(30)

  const handleRun = useCallback(async () => {
    setLoading(true)
    setOutput('')
    try {
      const res = await fetch(`${getBackendUrl()}/api/node/execute`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code, timeout }),
      })
      const data = await res.json()
      setOutput(data.stdout || data.output || data.stderr || JSON.stringify(data, null, 2))
    } catch (e: any) {
      setOutput('错误: ' + e.message)
    }
    setLoading(false)
  }, [code, timeout])

  return (
    <div className="space-y-3">
      {/* Toolbar */}
      <div className="flex items-center gap-2">
        <button onClick={handleRun} disabled={loading}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-white bg-[#5d63f0] hover:bg-[#4f54d4] disabled:opacity-50">
          {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
          运行
        </button>
        <button onClick={() => setCode(TEMPLATE)}
          className="flex items-center gap-1 px-2 py-1.5 rounded-lg text-xs text-gray-500 hover:bg-gray-100 dark:hover:bg-gray-800">
          <RotateCcw className="w-3 h-3" />
          重置
        </button>
        <div className="flex items-center gap-1 ml-auto">
          <span className="text-xs text-gray-400">超时:</span>
          <input type="number" value={timeout} onChange={e => setTimeout_(Number(e.target.value))}
            min={5} max={120} className="w-14 px-1 py-0.5 text-xs border rounded bg-transparent text-center" />
          <span className="text-xs text-gray-400">秒</span>
        </div>
      </div>

      {/* Code Editor */}
      <div className="relative">
        <div className="absolute top-2 left-2 text-[10px] text-gray-400 bg-gray-100 dark:bg-gray-800 px-1.5 py-0.5 rounded">
          <Terminal className="w-3 h-3 inline mr-0.5" />
          JavaScript
        </div>
        <textarea
          value={code} onChange={e => setCode(e.target.value)}
          spellCheck={false}
          className="w-full h-[200px] pt-7 px-3 pb-2 text-xs font-mono border rounded-lg bg-gray-50 dark:bg-gray-900 resize-none focus:border-[#5d63f0] focus:ring-1 focus:ring-[#5d63f0] outline-none"
        />
      </div>

      {/* Output */}
      {output && (
        <div className="space-y-1.5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-gray-400">输出</span>
            <button onClick={() => navigator.clipboard.writeText(output)}
              className="flex items-center gap-0.5 text-xs text-gray-400 hover:text-gray-600">
              <Copy className="w-3 h-3" /> 复制
            </button>
          </div>
          <pre className="text-xs font-mono bg-gray-900 text-gray-100 rounded-lg p-3 max-h-[200px] overflow-auto whitespace-pre-wrap">
            {output}
          </pre>
        </div>
      )}
    </div>
  )
}