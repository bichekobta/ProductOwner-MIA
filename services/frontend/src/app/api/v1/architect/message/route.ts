import { NextRequest } from 'next/server';
import { triggerArchitectEvents } from '../stream/route';

export async function POST(request: NextRequest) {
  try {
    const formData = await request.formData();
    const message = formData.get('message') as string;
    const agent = formData.get('agent') as string;

    console.log('🏗️ Architect message received:', { message, agent });

    // Log attached files if any
    const files: File[] = [];
    for (const [key, value] of formData.entries()) {
      if (key.startsWith('file_') && value instanceof File) {
        files.push(value);
        console.log(`📎 File attached: ${value.name} (${value.size} bytes)`);
      }
    }

    // Trigger the architect event sequence
    const sessionId = 'demo-session-123'; // This should match the session_id from the stream
    triggerArchitectEvents(sessionId, message);

    // Simulate processing delay
    await new Promise(resolve => setTimeout(resolve, 500));

    // Return success response
    return new Response(JSON.stringify({
      success: true,
      agent: 'architect',
      message: 'Message received and processing started',
      messageId: Date.now().toString(),
      timestamp: new Date().toISOString(),
      filesReceived: files.length
    }), {
      status: 200,
      headers: {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Methods': 'POST',
        'Access-Control-Allow-Headers': 'Content-Type',
      },
    });

  } catch (error) {
    console.error('❌ Error processing architect message:', error);

    return new Response(JSON.stringify({
      success: false,
      error: 'Failed to process message',
      timestamp: new Date().toISOString()
    }), {
      status: 500,
      headers: {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
      },
    });
  }
}

export async function OPTIONS() {
  return new Response(null, {
    status: 200,
    headers: {
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Methods': 'POST, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type',
    },
  });
}