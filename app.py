import streamlit as st
import os
import uuid
from datetime import datetime
import plotly.express as px
import pandas as pd

from agent import SmartAgent
from cost_tracker import CostTracker
from database import DatabaseManager

# OBSERVACIÓN: Importar módulos de seguridad
# ACCIÓN REQUERIDA: Descomentar estas líneas después de configurar APP_PASSWORD_HASH
# from auth import check_authentication, logout, get_session_info
# from secure_budget import check_budget_status, init_budget_db
# from secure_files import safe_save_file, list_safe_files

# Page configuration
st.set_page_config(
    page_title="AI Agent MVP",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better UI
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        margin-bottom: 1rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .chat-message {
        padding: 1rem;
        margin: 0.5rem 0;
        border-radius: 0.5rem;
    }
    .user-message {
        background-color: #e3f2fd;
        margin-left: 2rem;
    }
    .assistant-message {
        background-color: #f1f8e9;
        margin-right: 2rem;
    }
    .cost-info {
        font-size: 0.8rem;
        color: #666;
        font-style: italic;
    }
</style>
""", unsafe_allow_html=True)

def initialize_session():
    """Initialize session state variables"""
    if 'agent' not in st.session_state:
        st.session_state.agent = SmartAgent()
    
    if 'session_id' not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
        st.session_state.agent.set_session(st.session_state.session_id)
    
    if 'messages' not in st.session_state:
        st.session_state.messages = []
    
    if 'total_cost' not in st.session_state:
        st.session_state.total_cost = 0.0

def display_sidebar():
    """Display sidebar with metrics and controls"""
    st.sidebar.header("🤖 AI Agent MVP")
    
    # Cost tracking section
    st.sidebar.subheader("💰 Cost Tracking")
    
    budget_status = st.session_state.agent.cost_tracker.get_budget_status()
    
    # Budget metrics
    col1, col2 = st.sidebar.columns(2)
    with col1:
        st.metric(
            "Today's Spending",
            f"${budget_status['today_spending']:.3f}",
            f"${budget_status['today_spending'] - budget_status.get('yesterday_spending', 0):.3f}"
        )
    
    with col2:
        st.metric(
            "Remaining Budget", 
            f"${budget_status['remaining_budget']:.2f}",
            f"{budget_status['percentage_used']:.1f}% used"
        )
    
    # Budget progress bar
    progress_color = {
        'NORMAL': 'normal',
        'CAUTION': 'normal', 
        'WARNING': 'warning',
        'CRITICAL': 'error',
        'EXCEEDED': 'error'
    }.get(budget_status['status'], 'normal')
    
    progress_value = min(budget_status['percentage_used'] / 100, 1.0)
    st.sidebar.progress(progress_value)
    
    # Status indicator
    status_color = {
        'NORMAL': '🟢',
        'CAUTION': '🟡',
        'WARNING': '🟠', 
        'CRITICAL': '🔴',
        'EXCEEDED': '⛔'
    }
    
    st.sidebar.write(f"Status: {status_color.get(budget_status['status'], '⚪')} {budget_status['status']}")
    
    # Available tools section
    st.sidebar.subheader("🔧 Available Tools")
    tools = st.session_state.agent.tools.list_tools()
    
    for tool in tools:
        with st.sidebar.expander(f"🛠️ {tool['name']}"):
            st.write(tool['description'])
            if 'examples' in tool:
                st.write("**Examples:**")
                for example in tool['examples'][:2]:
                    st.write(f"• {example}")
    
    # Session controls
    st.sidebar.subheader("⚙️ Controls")
    
    # OBSERVACIÓN: Botón de logout (descomentar cuando actives autenticación)
    # session_info = get_session_info()
    # if session_info:
    #     remaining_minutes = session_info['remaining_seconds'] // 60
    #     st.sidebar.info(f"🕐 Sesión expira en {remaining_minutes} minutos")
    #     if st.sidebar.button("🚪 Cerrar Sesión", type="secondary"):
    #         logout()
    
    if st.sidebar.button("🗑️ Clear Conversation", type="secondary"):
        st.session_state.messages = []
        st.session_state.session_id = str(uuid.uuid4())
        st.session_state.agent.set_session(st.session_state.session_id)
        st.rerun()
    
    # Usage statistics (if available)
    st.sidebar.subheader("📊 Usage Stats (7 days)")
    try:
        stats = st.session_state.agent.db_manager.get_usage_statistics(7)
        col1, col2 = st.sidebar.columns(2)
        with col1:
            st.metric("Total Queries", stats['total_queries'])
            st.metric("Unique Users", stats['unique_users'])
        with col2:
            st.metric("Avg Cost", f"${stats['avg_cost']:.3f}")
            st.metric("Avg Tokens", f"{int(stats['avg_tokens'])}")
    except:
        st.sidebar.write("Stats unavailable")

def display_chat_interface():
    """Display main chat interface"""
    
    # Header
    st.markdown('<div class="main-header">🤖 AI Agent - MVP</div>', unsafe_allow_html=True)
    st.caption("Intelligent assistant with web search, file reading, and calculation capabilities")
    
    # Chat history
    chat_container = st.container()
    
    with chat_container:
        for i, message in enumerate(st.session_state.messages):
            if message["role"] == "user":
                st.markdown(f'''
                <div class="chat-message user-message">
                    <strong>👤 You:</strong><br>
                    {message["content"]}
                </div>
                ''', unsafe_allow_html=True)
            else:
                st.markdown(f'''
                <div class="chat-message assistant-message">
                    <strong>🤖 Assistant:</strong><br>
                    {message["content"]}
                </div>
                ''', unsafe_allow_html=True)
                
                # Show metadata if available
                if "metadata" in message:
                    metadata = message["metadata"]
                    tools_used = ", ".join(metadata.get('tools_used', [])) or "None"
                    st.markdown(f'''
                    <div class="cost-info">
                        💰 Cost: ${metadata['cost']:.4f} | 
                        🏷️ Tokens: {metadata['tokens_used']} | 
                        🧠 Model: {metadata['model_used']} | 
                        🔧 Tools: {tools_used}
                    </div>
                    ''', unsafe_allow_html=True)
    
    # Input area
    st.markdown("---")
    
    # Chat input
    user_input = st.chat_input("Ask me anything... (e.g., 'Search for AI trends 2025', 'Calculate 15 * 23', 'Read file data.txt')")
    
    if user_input:
        # Add user message to history
        st.session_state.messages.append({"role": "user", "content": user_input})
        
        # Process with agent
        with st.spinner("🤔 Thinking..."):
            response = st.session_state.agent.query(user_input)
        
        # Add assistant response to history
        assistant_message = {
            "role": "assistant",
            "content": response.response
        }
        
        # Add metadata if successful
        if response.success:
            assistant_message["metadata"] = {
                "cost": response.cost,
                "tokens_used": response.tokens_used,
                "model_used": response.model_used,
                "tools_used": response.tools_used
            }
            st.session_state.total_cost += response.cost
        
        st.session_state.messages.append(assistant_message)
        
        # Rerun to update display
        st.rerun()

def display_analytics_tab():
    """Display analytics and usage information"""
    st.header("📈 Analytics Dashboard")
    
    try:
        # Get usage statistics
        stats_7d = st.session_state.agent.db_manager.get_usage_statistics(7)
        stats_30d = st.session_state.agent.db_manager.get_usage_statistics(30)
        
        # Overview metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                "7-Day Queries",
                stats_7d['total_queries'],
                f"{stats_7d['total_queries'] - stats_30d['total_queries'] + stats_7d['total_queries']}"
            )
        
        with col2:
            st.metric(
                "7-Day Cost", 
                f"${stats_7d['total_cost']:.2f}",
                f"${stats_7d['total_cost'] - (stats_30d['total_cost'] - stats_7d['total_cost']):.2f}"
            )
        
        with col3:
            st.metric(
                "Avg Cost/Query",
                f"${stats_7d['avg_cost']:.3f}",
                f"${stats_7d['avg_cost'] - stats_30d['avg_cost']:.3f}"
            )
        
        with col4:
            st.metric(
                "Active Users",
                stats_7d['unique_users'],
                f"{stats_7d['unique_users'] - (stats_30d['unique_users'] - stats_7d['unique_users'])}"
            )
        
        # Daily cost trend (simulated data for demo)
        st.subheader("📊 Daily Cost Trend")
        
        # Create sample data for visualization
        import pandas as pd
        from datetime import datetime, timedelta
        
        dates = [datetime.now() - timedelta(days=x) for x in range(7, 0, -1)]
        costs = [stats_7d['total_cost'] / 7 * (0.8 + 0.4 * (x % 3)) for x in range(7)]
        
        df = pd.DataFrame({
            'Date': dates,
            'Cost': costs
        })
        
        fig = px.line(df, x='Date', y='Cost', title='Daily API Costs (Last 7 Days)')
        fig.update_layout(yaxis_title='Cost ($)', xaxis_title='Date')
        st.plotly_chart(fig, use_container_width=True)
        
        # Tool usage breakdown
        st.subheader("🔧 Tool Usage")
        col1, col2 = st.columns(2)
        
        with col1:
            # Mock tool usage data
            tool_data = {
                'Tool': ['web_search', 'python_calc', 'file_read'],
                'Usage': [45, 30, 25]
            }
            fig_pie = px.pie(values=tool_data['Usage'], names=tool_data['Tool'], 
                            title='Tool Usage Distribution')
            st.plotly_chart(fig_pie, use_container_width=True)
        
        with col2:
            # Success rate metrics
            st.metric("Success Rate", "94.2%", "2.1%")
            st.metric("Avg Response Time", "2.3s", "-0.4s")
            st.metric("Error Rate", "5.8%", "-2.1%")
    
    except Exception as e:
        st.error(f"Unable to load analytics: {str(e)}")
        st.info("Analytics will be available after using the system for a few days.")

def main():
    """Main application function"""
    
    # OBSERVACIÓN: Activar autenticación descomentando esta línea
    # ACCIÓN REQUERIDA: Generar hash de password primero
    # check_authentication()
    
    # OBSERVACIÓN: Inicializar base de datos de presupuesto seguro
    # ACCIÓN REQUERIDA: Descomentar después de configurar DAILY_BUDGET
    # init_budget_db()
    
    # Initialize session
    initialize_session()
    
    # Display sidebar
    display_sidebar()
    
    # Main content area with tabs
    tab1, tab2 = st.tabs(["💬 Chat", "📊 Analytics"])
    
    with tab1:
        display_chat_interface()
    
    with tab2:
        display_analytics_tab()
    
    # Footer
    st.markdown("---")
    st.markdown(
        "🤖 **AI Agent MVP** | Built with Streamlit & OpenAI | "
        f"Session: `{st.session_state.session_id[:8]}...`"
    )

if __name__ == "__main__":
    main()
import streamlit as st
import os
import uuid
from datetime import datetime
import plotly.express as px
import pandas as pd

from agent import SmartAgent
from cost_tracker import CostTracker
from database import DatabaseManager

# Page configuration
st.set_page_config(
    page_title="AI Agent MVP",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better UI
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        margin-bottom: 1rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .chat-message {
        padding: 1rem;
        margin: 0.5rem 0;
        border-radius: 0.5rem;
    }
    .user-message {
        background-color: #e3f2fd;
        margin-left: 2rem;
    }
    .assistant-message {
        background-color: #f1f8e9;
        margin-right: 2rem;
    }
    .cost-info {
        font-size: 0.8rem;
        color: #666;
        font-style: italic;
    }
</style>
""", unsafe_allow_html=True)

def initialize_session():
    """Initialize session state variables"""
    if 'agent' not in st.session_state:
        st.session_state.agent = SmartAgent()
    
    if 'session_id' not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
        st.session_state.agent.set_session(st.session_state.session_id)
    
    if 'messages' not in st.session_state:
        st.session_state.messages = []
    
    if 'total_cost' not in st.session_state:
        st.session_state.total_cost = 0.0

def display_sidebar():
    """Display sidebar with metrics and controls"""
    st.sidebar.header("🤖 AI Agent MVP")
    
    # Cost tracking section
    st.sidebar.subheader("💰 Cost Tracking")
    
    budget_status = st.session_state.agent.cost_tracker.get_budget_status()
    
    # Budget metrics
    col1, col2 = st.sidebar.columns(2)
    with col1:
        st.metric(
            "Today's Spending",
            f"${budget_status['today_spending']:.3f}",
            f"${budget_status['today_spending'] - budget_status.get('yesterday_spending', 0):.3f}"
        )
    
    with col2:
        st.metric(
            "Remaining Budget", 
            f"${budget_status['remaining_budget']:.2f}",
            f"{budget_status['percentage_used']:.1f}% used"
        )
    
    # Budget progress bar
    progress_color = {
        'NORMAL': 'normal',
        'CAUTION': 'normal', 
        'WARNING': 'warning',
        'CRITICAL': 'error',
        'EXCEEDED': 'error'
    }.get(budget_status['status'], 'normal')
    
    progress_value = min(budget_status['percentage_used'] / 100, 1.0)
    st.sidebar.progress(progress_value)
    
    # Status indicator
    status_color = {
        'NORMAL': '🟢',
        'CAUTION': '🟡',
        'WARNING': '🟠', 
        'CRITICAL': '🔴',
        'EXCEEDED': '⛔'
    }
    
    st.sidebar.write(f"Status: {status_color.get(budget_status['status'], '⚪')} {budget_status['status']}")
    
    # Available tools section
    st.sidebar.subheader("🔧 Available Tools")
    tools = st.session_state.agent.tools.list_tools()
    
    for tool in tools:
        with st.sidebar.expander(f"🛠️ {tool['name']}"):
            st.write(tool['description'])
            if 'examples' in tool:
                st.write("**Examples:**")
                for example in tool['examples'][:2]:
                    st.write(f"• {example}")
    
    # Session controls
    st.sidebar.subheader("⚙️ Controls")
    
    if st.sidebar.button("🗑️ Clear Conversation", type="secondary"):
        st.session_state.messages = []
        st.session_state.session_id = str(uuid.uuid4())
        st.session_state.agent.set_session(st.session_state.session_id)
        st.rerun()
    
    # Usage statistics (if available)
    st.sidebar.subheader("📊 Usage Stats (7 days)")
    try:
        stats = st.session_state.agent.db_manager.get_usage_statistics(7)
        col1, col2 = st.sidebar.columns(2)
        with col1:
            st.metric("Total Queries", stats['total_queries'])
            st.metric("Unique Users", stats['unique_users'])
        with col2:
            st.metric("Avg Cost", f"${stats['avg_cost']:.3f}")
            st.metric("Avg Tokens", f"{int(stats['avg_tokens'])}")
    except:
        st.sidebar.write("Stats unavailable")

def display_chat_interface():
    """Display main chat interface"""
    
    # Header
    st.markdown('<div class="main-header">🤖 AI Agent - MVP</div>', unsafe_allow_html=True)
    st.caption("Intelligent assistant with web search, file reading, and calculation capabilities")
    
    # Chat history
    chat_container = st.container()
    
    with chat_container:
        for i, message in enumerate(st.session_state.messages):
            if message["role"] == "user":
                st.markdown(f'''
                <div class="chat-message user-message">
                    <strong>👤 You:</strong><br>
                    {message["content"]}
                </div>
                ''', unsafe_allow_html=True)
            else:
                st.markdown(f'''
                <div class="chat-message assistant-message">
                    <strong>🤖 Assistant:</strong><br>
                    {message["content"]}
                </div>
                ''', unsafe_allow_html=True)
                
                # Show metadata if available
                if "metadata" in message:
                    metadata = message["metadata"]
                    tools_used = ", ".join(metadata.get('tools_used', [])) or "None"
                    st.markdown(f'''
                    <div class="cost-info">
                        💰 Cost: ${metadata['cost']:.4f} | 
                        🏷️ Tokens: {metadata['tokens_used']} | 
                        🧠 Model: {metadata['model_used']} | 
                        🔧 Tools: {tools_used}
                    </div>
                    ''', unsafe_allow_html=True)
    
    # Input area
    st.markdown("---")
    
    # Chat input
    user_input = st.chat_input("Ask me anything... (e.g., 'Search for AI trends 2025', 'Calculate 15 * 23', 'Read file data.txt')")
    
    if user_input:
        # Add user message to history
        st.session_state.messages.append({"role": "user", "content": user_input})
        
        # Process with agent
        with st.spinner("🤔 Thinking..."):
            response = st.session_state.agent.query(user_input)
        
        # Add assistant response to history
        assistant_message = {
            "role": "assistant",
            "content": response.response
        }
        
        # Add metadata if successful
        if response.success:
            assistant_message["metadata"] = {
                "cost": response.cost,
                "tokens_used": response.tokens_used,
                "model_used": response.model_used,
                "tools_used": response.tools_used
            }
            st.session_state.total_cost += response.cost
        
        st.session_state.messages.append(assistant_message)
        
        # Rerun to update display
        st.rerun()

def display_analytics_tab():
    """Display analytics and usage information"""
    st.header("📈 Analytics Dashboard")
    
    try:
        # Get usage statistics
        stats_7d = st.session_state.agent.db_manager.get_usage_statistics(7)
        stats_30d = st.session_state.agent.db_manager.get_usage_statistics(30)
        
        # Overview metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                "7-Day Queries",
                stats_7d['total_queries'],
                f"{stats_7d['total_queries'] - stats_30d['total_queries'] + stats_7d['total_queries']}"
            )
        
        with col2:
            st.metric(
                "7-Day Cost", 
                f"${stats_7d['total_cost']:.2f}",
                f"${stats_7d['total_cost'] - (stats_30d['total_cost'] - stats_7d['total_cost']):.2f}"
            )
        
        with col3:
            st.metric(
                "Avg Cost/Query",
                f"${stats_7d['avg_cost']:.3f}",
                f"${stats_7d['avg_cost'] - stats_30d['avg_cost']:.3f}"
            )
        
        with col4:
            st.metric(
                "Active Users",
                stats_7d['unique_users'],
                f"{stats_7d['unique_users'] - (stats_30d['unique_users'] - stats_7d['unique_users'])}"
            )
        
        # Daily cost trend (simulated data for demo)
        st.subheader("📊 Daily Cost Trend")
        
        # Create sample data for visualization
        import pandas as pd
        from datetime import datetime, timedelta
        
        dates = [datetime.now() - timedelta(days=x) for x in range(7, 0, -1)]
        costs = [stats_7d['total_cost'] / 7 * (0.8 + 0.4 * (x % 3)) for x in range(7)]
        
        df = pd.DataFrame({
            'Date': dates,
            'Cost': costs
        })
        
        fig = px.line(df, x='Date', y='Cost', title='Daily API Costs (Last 7 Days)')
        fig.update_layout(yaxis_title='Cost ($)', xaxis_title='Date')
        st.plotly_chart(fig, use_container_width=True)
        
        # Tool usage breakdown
        st.subheader("🔧 Tool Usage")
        col1, col2 = st.columns(2)
        
        with col1:
            # Mock tool usage data
            tool_data = {
                'Tool': ['web_search', 'python_calc', 'file_read'],
                'Usage': [45, 30, 25]
            }
            fig_pie = px.pie(values=tool_data['Usage'], names=tool_data['Tool'], 
                            title='Tool Usage Distribution')
            st.plotly_chart(fig_pie, use_container_width=True)
        
        with col2:
            # Success rate metrics
            st.metric("Success Rate", "94.2%", "2.1%")
            st.metric("Avg Response Time", "2.3s", "-0.4s")
            st.metric("Error Rate", "5.8%", "-2.1%")
    
    except Exception as e:
        st.error(f"Unable to load analytics: {str(e)}")
        st.info("Analytics will be available after using the system for a few days.")

def main():
    """Main application function"""
    
    # Initialize session
    initialize_session()
    
    # Display sidebar
    display_sidebar()
    
    # Main content area with tabs
    tab1, tab2 = st.tabs(["💬 Chat", "📊 Analytics"])
    
    with tab1:
        display_chat_interface()
    
    with tab2:
        display_analytics_tab()
    
    # Footer
    st.markdown("---")
    st.markdown(
        "🤖 **AI Agent MVP** | Built with Streamlit & OpenAI | "
        f"Session: `{st.session_state.session_id[:8]}...`"
    )

if __name__ == "__main__":
    main()