import { useState } from 'react'
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native'
import { SafeAreaView } from 'react-native-safe-area-context'

type Message = { role: 'user' | 'assistant'; text: string }
type ChatResult = { answer?: string; error?: boolean }

export default function ChatScreen() {
  const [api, setApi] = useState('http://localhost:8000')
  const [org, setOrg] = useState('ab-org')
  const [project, setProject] = useState('')
  const [pat, setPat] = useState('')
  const [prompt, setPrompt] = useState('')
  const [busy, setBusy] = useState(false)
  const [open, setOpen] = useState(false)
  const [messages, setMessages] = useState<Message[]>([{ role: 'assistant', text: 'Welcome to AChat. Connect to your ADO API and ask about projects, repositories, pipelines or permissions.' }])

  async function send() {
    const question = prompt.trim()
    if (!question || busy) return
    setMessages(current => [...current, { role: 'user', text: question }])
    setPrompt(''); setBusy(true)
    try {
      const response = await fetch(`${api.replace(/\/$/, '')}/api/chat`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: question, organization: org, project: project || null, auth: { mode: 'pat', pat } }),
      })
      const data = await response.json() as ChatResult
      if (!response.ok) throw new Error(data.answer || `Request failed (${response.status})`)
      setMessages(current => [...current, { role: 'assistant', text: data.answer || 'The API returned no answer.' }])
    } catch (error) {
      setMessages(current => [...current, { role: 'assistant', text: error instanceof Error ? error.message : 'Could not reach the ADO API.' }])
    } finally { setBusy(false); setPat('') }
  }

  return <SafeAreaView style={styles.safe}>
    <KeyboardAvoidingView style={styles.page} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <View style={styles.header}>
        <View style={styles.brand}><View style={styles.logo}><Text style={styles.logoText}>A</Text></View><View><Text style={styles.brandTitle}>AChat</Text><Text style={styles.caption}>DevOps assistant</Text></View></View>
        <Pressable accessibilityRole="button" accessibilityLabel="Connection settings" style={styles.circleButton} onPress={() => setOpen(!open)}><Text style={styles.gear}>⚙</Text></Pressable>
      </View>
      {open && <View style={styles.settings}>
        <Text style={styles.panelTitle}>Connection</Text>
        <TextInput style={styles.input} value={api} onChangeText={setApi} autoCapitalize="none" placeholder="ADO API URL" />
        <TextInput style={styles.input} value={org} onChangeText={setOrg} autoCapitalize="none" placeholder="Azure DevOps organization" />
        <TextInput style={styles.input} value={project} onChangeText={setProject} placeholder="Project (optional)" />
        <TextInput style={styles.input} value={pat} onChangeText={setPat} secureTextEntry autoCapitalize="none" placeholder="Personal access token" />
        <Text style={styles.hint}>PAT stays in memory and clears after sending a request.</Text>
      </View>}
      <ScrollView contentContainerStyle={styles.thread} keyboardShouldPersistTaps="handled">
        {messages.map((message, index) => <View key={index} style={[styles.message, message.role === 'user' ? styles.userMessage : styles.agentMessage]}>
          <Text style={styles.messageName}>{message.role === 'user' ? 'You' : 'AChat'}</Text><Text style={styles.messageText}>{message.text}</Text>
        </View>)}
        {busy && <Text style={styles.hint}>Looking up Azure DevOps…</Text>}
      </ScrollView>
      <View style={styles.composer}>
        <TextInput style={styles.composerInput} value={prompt} onChangeText={setPrompt} placeholder="Ask about your Azure DevOps organization…" multiline onSubmitEditing={() => void send()} />
        <Pressable accessibilityRole="button" accessibilityLabel="Send" disabled={!prompt.trim() || busy} style={[styles.send, (!prompt.trim() || busy) && styles.sendDisabled]} onPress={() => void send()}><Text style={styles.sendText}>↑</Text></Pressable>
      </View>
      <Text style={styles.footer}>Read-only ADO access · verify important findings</Text>
    </KeyboardAvoidingView>
  </SafeAreaView>
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: '#eef1fa' }, page: { flex: 1, paddingHorizontal: 14, paddingTop: 8, paddingBottom: 8 },
  header: { minHeight: 62, paddingHorizontal: 15, borderRadius: 21, backgroundColor: 'rgba(255,255,255,0.78)', borderColor: 'rgba(112,125,157,0.18)', borderWidth: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', shadowColor: '#475276', shadowOpacity: 0.1, shadowRadius: 18, shadowOffset: { width: 0, height: 8 }, elevation: 3 },
  brand: { flexDirection: 'row', alignItems: 'center', gap: 10 }, logo: { width: 36, height: 36, borderRadius: 12, alignItems: 'center', justifyContent: 'center', backgroundColor: '#6d79eb' }, logoText: { color: 'white', fontSize: 20, fontWeight: '800' }, brandTitle: { color: '#202334', fontSize: 15, fontWeight: '700' }, caption: { color: '#777d8d', fontSize: 11, marginTop: 2 }, circleButton: { width: 37, height: 37, borderRadius: 19, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(236,239,248,.8)' }, gear: { color: '#656c7b', fontSize: 18 },
  settings: { marginTop: 10, padding: 14, borderRadius: 19, backgroundColor: 'rgba(255,255,255,.86)', borderWidth: 1, borderColor: 'rgba(112,125,157,.18)', gap: 8 }, panelTitle: { color: '#242638', fontSize: 14, fontWeight: '700', marginBottom: 1 }, input: { minHeight: 42, borderWidth: 1, borderColor: '#e2e5ed', backgroundColor: '#fff', borderRadius: 11, paddingHorizontal: 12, color: '#242638', fontSize: 13 }, hint: { color: '#818797', fontSize: 11, lineHeight: 16 },
  thread: { paddingTop: 18, paddingBottom: 18, gap: 15 }, message: { padding: 15, borderRadius: 18, maxWidth: '94%' }, agentMessage: { alignSelf: 'flex-start', backgroundColor: 'rgba(255,255,255,.8)', borderWidth: 1, borderColor: 'rgba(115,126,158,.15)' }, userMessage: { alignSelf: 'flex-end', backgroundColor: '#e2e8ff', borderWidth: 1, borderColor: 'rgba(105,127,226,.14)' }, messageName: { color: '#626d91', fontSize: 11, fontWeight: '700', marginBottom: 6 }, messageText: { color: '#303342', fontSize: 14, lineHeight: 21 },
  composer: { flexDirection: 'row', alignItems: 'flex-end', gap: 8, padding: 9, borderRadius: 22, backgroundColor: 'rgba(255,255,255,.9)', borderWidth: 1, borderColor: 'rgba(112,125,157,.22)', shadowColor: '#475276', shadowOpacity: .1, shadowRadius: 17, shadowOffset: { width: 0, height: 7 }, elevation: 3 }, composerInput: { flex: 1, minHeight: 43, maxHeight: 120, paddingHorizontal: 9, paddingVertical: 10, color: '#252738', fontSize: 14 }, send: { width: 37, height: 37, borderRadius: 20, alignItems: 'center', justifyContent: 'center', backgroundColor: '#687fea' }, sendDisabled: { opacity: .42 }, sendText: { color: 'white', fontSize: 22, fontWeight: '700', lineHeight: 25 }, footer: { textAlign: 'center', color: '#9298a5', fontSize: 10, paddingTop: 8 },
})
