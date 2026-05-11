# Graphify Knowledge Graph

This workspace has an automated knowledge graph system powered by Graphify.

## 📊 Current Graph Status

- **Graph Built**: ✅ Initial graph created
- **Auto-Update**: ✅ Git hooks configured
- **Files**: `graph.json`, `graph.html`, `GRAPH_REPORT.md`

## 🚀 Usage

### Manual Updates
```bash
# Update graph after changes
/graphify . --update

# Rebuild from scratch
/graphify .

# Query the graph
/graphify query "what connects auth to database?"

# Export visualizations
graphify export callflow-html
```

### Auto-Update System

The graph automatically detects when updates are needed:

1. **Git Commits**: Post-commit hook creates update marker
2. **Manual Check**: Run VS Code task "Graphify: Check for Updates"
3. **Update**: Use `/graphify . --update` when ready

### Files Created

- `graph.json` - Machine-readable graph data
- `graph.html` - Interactive web visualization
- `GRAPH_REPORT.md` - Architecture summary
- `.graphify_update_needed` - Update marker file

## 🔧 Architecture Insights

**Core Functions** (most connected):
- `run_chat()` - Main chat video generation pipeline
- `generate_tts()` - Text-to-speech processing
- `create_final_video()` - Video rendering
- `merge_audio()` - Audio processing
- `generate_chat_images()` - UI mockup generation

**Key Connections**:
- API endpoints → Chat engine modules
- TTS → Audio processing → Video generation
- Image generation → Video composition

## 📈 Next Steps

1. Make changes to your code
2. Commit changes: `git add . && git commit -m "your changes"`
3. Check for updates: Run "Graphify: Check for Updates" task
4. Update graph: `/graphify . --update`
5. View results in `graph.html` or `GRAPH_REPORT.md`