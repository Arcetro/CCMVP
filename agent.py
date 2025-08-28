import openai
import json
import hashlib
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass

from config import MODELS, MAX_TOKENS_PER_QUERY, OPENAI_API_KEY
from tools import ToolRegistry
from cost_tracker import CostTracker, CostMetrics
from database import DatabaseManager, QueryRecord

@dataclass
class AgentResponse:
    response: str
    cost: float
    tokens_used: int
    model_used: str
    tools_used: List[str]
    success: bool
    error_message: Optional[str] = None

class SmartAgent:
    def __init__(self, db_path: str = "data/agent.db"):
        # Initialize OpenAI client
        if not OPENAI_API_KEY:
            raise ValueError("OpenAI API key not found. Set OPENAI_API_KEY environment variable.")
        
        self.client = openai.OpenAI(api_key=OPENAI_API_KEY)
        
        # Initialize components
        self.tools = ToolRegistry()
        self.cost_tracker = CostTracker(db_path)
        self.db_manager = DatabaseManager(db_path)
        
        # Agent state
        self.session_id = None
    
    def set_session(self, session_id: str):
        """Set the current session ID"""
        self.session_id = session_id
    
    def select_model(self, query: str) -> str:
        """Select appropriate model based on query complexity"""
        # Heuristics for model selection
        simple_indicators = [
            len(query) < 100,
            query.count('?') == 1,
            any(word in query.lower() for word in ['calculate', 'what is', 'how much', 'compute'])
        ]
        
        complex_indicators = [
            'analyze' in query.lower(),
            'compare' in query.lower(),
            'explain why' in query.lower(),
            'detailed' in query.lower(),
            len(query) > 200,
            query.count('?') > 1
        ]
        
        if sum(complex_indicators) >= 2:
            return "balanced"  # gpt-4o-mini
        elif sum(simple_indicators) >= 2:
            return "cheap"     # gpt-3.5-turbo
        else:
            return "balanced"  # Default to balanced option
    
    def create_system_prompt(self) -> str:
        """Create system prompt with available tools"""
        tools_description = "\n".join([
            f"- {tool['name']}: {tool['description']}"
            for tool in self.tools.list_tools()
        ])
        
        return f"""You are a helpful AI assistant with access to specialized tools.

Available tools:
{tools_description}

When you need to use a tool, respond with:
TOOL: tool_name
PARAMS: {{"param1": "value1", "param2": "value2"}}

Guidelines:
- Be concise and direct to minimize token usage
- Use tools when they would provide better/current information
- Always provide helpful responses even if tools fail
- Focus on the user's specific question

Be efficient with tokens while maintaining helpfulness."""
    
    def parse_tool_call(self, response: str) -> Tuple[Optional[str], Dict]:
        """Parse tool call from LLM response"""
        lines = response.strip().split('\n')
        tool_name = None
        params = {}
        
        for line in lines:
            line = line.strip()
            if line.startswith('TOOL: '):
                tool_name = line[6:].strip()
            elif line.startswith('PARAMS: '):
                try:
                    params_str = line[8:].strip()
                    params = json.loads(params_str)
                except json.JSONDecodeError:
                    # Try to extract params manually for simple cases
                    params = {}
        
        return tool_name, params
    
    def query(self, user_message: str, include_history: bool = True) -> AgentResponse:
        """Process user query and return response"""
        start_time = datetime.now()
        
        try:
            # Model selection
            model_type = self.select_model(user_message)
            model_config = MODELS[model_type]
            
            # Cost estimation and budget check
            estimated_cost = self.cost_tracker.estimate_cost(user_message, model_type)
            if not self.cost_tracker.can_afford_query(estimated_cost):
                budget_status = self.cost_tracker.get_budget_status()
                return AgentResponse(
                    response=f"⚠️ Daily budget exceeded. Spent: ${budget_status['today_spending']:.3f} of ${budget_status['daily_budget']:.2f}",
                    cost=0,
                    tokens_used=0,
                    model_used=model_config["name"],
                    tools_used=[],
                    success=False,
                    error_message="Budget exceeded"
                )
            
            # Prepare conversation messages
            messages = [{"role": "system", "content": self.create_system_prompt()}]
            
            # Add conversation history if requested
            if include_history and self.session_id:
                history = self.db_manager.get_conversation_history(self.session_id, limit=5)
                for item in history:
                    messages.append({"role": "user", "content": item["query"]})
                    messages.append({"role": "assistant", "content": item["response"]})
            
            # Add current user message
            messages.append({"role": "user", "content": user_message})
            
            # Make initial LLM call
            response = self.client.chat.completions.create(
                model=model_config["name"],
                messages=messages,
                max_tokens=min(MAX_TOKENS_PER_QUERY, model_config["max_tokens"]),
                temperature=0.1
            )
            
            assistant_response = response.choices[0].message.content
            tokens_used = response.usage.total_tokens
            tools_used = []
            
            # Check if tool usage is needed
            tool_name, params = self.parse_tool_call(assistant_response)
            
            if tool_name:
                # Execute tool
                tool_result = self.tools.execute_tool(tool_name, **params)
                tools_used.append(tool_name)
                
                # Second LLM call with tool result
                messages.append({"role": "assistant", "content": assistant_response})
                messages.append({"role": "user", "content": f"Tool result from {tool_name}: {tool_result}"})
                
                final_response = self.client.chat.completions.create(
                    model=model_config["name"],
                    messages=messages,
                    max_tokens=MAX_TOKENS_PER_QUERY,
                    temperature=0.1
                )
                
                assistant_response = final_response.choices[0].message.content
                tokens_used += final_response.usage.total_tokens
            
            # Calculate final cost
            actual_cost = self.cost_tracker.calculate_actual_cost(tokens_used, model_type)
            
            # Create response object
            agent_response = AgentResponse(
                response=assistant_response,
                cost=actual_cost,
                tokens_used=tokens_used,
                model_used=model_config["name"],
                tools_used=tools_used,
                success=True
            )
            
            # Log to database
            if self.session_id:
                query_record = QueryRecord(
                    timestamp=start_time,
                    user_session=self.session_id,
                    query_text=user_message,
                    response_text=assistant_response,
                    tokens_used=tokens_used,
                    cost=actual_cost,
                    model_used=model_config["name"],
                    tools_used=tools_used,
                    success=True
                )
                self.db_manager.save_query(query_record)
            
            return agent_response
            
        except openai.APITimeoutError:
            error_msg = "OpenAI API timeout. Please try again."
            return self._create_error_response(error_msg, model_config["name"])
        
        except openai.APIError as e:
            error_msg = f"OpenAI API error: {str(e)}"
            return self._create_error_response(error_msg, model_config["name"])
        
        except Exception as e:
            error_msg = f"Unexpected error: {str(e)}"
            return self._create_error_response(error_msg, model_config.get("name", "unknown"))
    
    def _create_error_response(self, error_message: str, model_name: str) -> AgentResponse:
        """Create error response object"""
        if self.session_id:
            query_record = QueryRecord(
                timestamp=datetime.now(),
                user_session=self.session_id,
                query_text="[ERROR]",
                response_text=error_message,
                tokens_used=0,
                cost=0,
                model_used=model_name,
                tools_used=[],
                success=False,
                error_message=error_message
            )
            self.db_manager.save_query(query_record)
        
        return AgentResponse(
            response=f"I apologize, but I encountered an error: {error_message}",
            cost=0,
            tokens_used=0,
            model_used=model_name,
            tools_used=[],
            success=False,
            error_message=error_message
        )
    
    def get_conversation_history(self, limit: int = 10) -> List[Dict]:
        """Get conversation history for current session"""
        if not self.session_id:
            return []
        return self.db_manager.get_conversation_history(self.session_id, limit)