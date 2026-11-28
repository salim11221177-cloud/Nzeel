import 'dart:convert';
import 'dart:math';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

// عنوان الخادم: يُمرَّر وقت البناء  --dart-define=API_URL=https://your-server.com
const String _envUrl = String.fromEnvironment('API_URL');
final String kApiUrl = _envUrl.isEmpty ? 'http://10.0.2.2:8000' : _envUrl;

void main() => runApp(const NazeelApp());

class NazeelApp extends StatelessWidget {
  const NazeelApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'نزيل ذكي',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(
          colorSchemeSeed: const Color(0xFF0E7C86),
          useMaterial3: true,
        ),
        builder: (c, child) =>
            Directionality(textDirection: TextDirection.rtl, child: child!),
        home: const ChatScreen(),
      );
}

class Msg {
  final String text;
  final bool mine;
  Msg(this.text, this.mine);
}

class ChatScreen extends StatefulWidget {
  const ChatScreen({super.key});
  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final _ctrl = TextEditingController();
  final _scroll = ScrollController();
  final _msgs = <Msg>[
    Msg('أهلًا بك في نزيل ذكي 👋\nاكتب طلبك مثل: «أبغى غرفة لشخصين في عدن 3 ليالي بأقل من 60 دولار».', false)
  ];
  final String _session = 'u${Random().nextInt(1 << 30)}';
  bool _loading = false;

  Future<void> _send([String? preset]) async {
    final text = (preset ?? _ctrl.text).trim();
    if (text.isEmpty || _loading) return;
    setState(() {
      _msgs.add(Msg(text, true));
      _loading = true;
      _ctrl.clear();
    });
    _toBottom();
    String reply;
    try {
      final r = await http
          .post(Uri.parse('$kApiUrl/chat'),
              headers: {'Content-Type': 'application/json; charset=utf-8'},
              body: jsonEncode({'session_id': _session, 'message': text}))
          .timeout(const Duration(seconds: 60));
      reply = r.statusCode == 200
          ? (jsonDecode(utf8.decode(r.bodyBytes))['reply'] as String)
          : 'تعذّر الحصول على رد (${r.statusCode}). حاول مرة أخرى.';
    } catch (e) {
      reply = 'تعذّر الاتصال بالخادم. تأكد من الإنترنت ومن تشغيل الخادم.';
    }
    if (!mounted) return;
    setState(() {
      _msgs.add(Msg(reply, false));
      _loading = false;
    });
    _toBottom();
  }

  void _toBottom() => WidgetsBinding.instance.addPostFrameCallback((_) {
        if (_scroll.hasClients) {
          _scroll.animateTo(_scroll.position.maxScrollExtent + 120,
              duration: const Duration(milliseconds: 250), curve: Curves.easeOut);
        }
      });

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(
        title: const Text('نزيل ذكي'),
        backgroundColor: cs.primary,
        foregroundColor: cs.onPrimary,
      ),
      body: Column(children: [
        SizedBox(
          height: 48,
          child: ListView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
            children: [
              for (final s in [
                'فنادق في عدن لعائلة من 4 أشخاص',
                'غرفة مزدوجة في صنعاء بأقل من 50 دولار',
                'رحلة سياحية في المكلا لشخصين',
              ])
                Padding(
                  padding: const EdgeInsetsDirectional.only(end: 6),
                  child: ActionChip(label: Text(s), onPressed: () => _send(s)),
                ),
            ],
          ),
        ),
        Expanded(
          child: ListView.builder(
            controller: _scroll,
            padding: const EdgeInsets.all(12),
            itemCount: _msgs.length + (_loading ? 1 : 0),
            itemBuilder: (c, i) {
              if (i == _msgs.length) {
                return const Align(
                    alignment: AlignmentDirectional.centerStart,
                    child: Padding(
                        padding: EdgeInsets.all(8),
                        child: SizedBox(
                            width: 20, height: 20,
                            child: CircularProgressIndicator(strokeWidth: 2))));
              }
              final m = _msgs[i];
              return Align(
                alignment: m.mine
                    ? AlignmentDirectional.centerStart
                    : AlignmentDirectional.centerEnd,
                child: Container(
                  margin: const EdgeInsets.symmetric(vertical: 4),
                  padding: const EdgeInsets.all(12),
                  constraints: BoxConstraints(
                      maxWidth: MediaQuery.of(context).size.width * 0.82),
                  decoration: BoxDecoration(
                    color: m.mine ? cs.primary : cs.surfaceContainerHighest,
                    borderRadius: BorderRadius.circular(16),
                  ),
                  child: SelectableText(m.text,
                      style: TextStyle(
                          color: m.mine ? cs.onPrimary : cs.onSurface,
                          height: 1.4)),
                ),
              );
            },
          ),
        ),
        SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(8, 4, 8, 8),
            child: Row(children: [
              Expanded(
                child: TextField(
                  controller: _ctrl,
                  onSubmitted: (_) => _send(),
                  textInputAction: TextInputAction.send,
                  decoration: InputDecoration(
                    hintText: 'اكتب طلب الحجز...',
                    border: OutlineInputBorder(
                        borderRadius: BorderRadius.circular(24)),
                    contentPadding:
                        const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                  ),
                ),
              ),
              const SizedBox(width: 8),
              IconButton.filled(
                  onPressed: _loading ? null : () => _send(),
                  icon: const Icon(Icons.send)),
            ]),
          ),
        ),
      ]),
    );
  }
}
